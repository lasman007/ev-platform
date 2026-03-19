"""Mobile API — all endpoints consumed by the React Native ride-sharing app.

Namespace: /api/v1/mobile/...

Sections:
  auth    — register, login, refresh, profile
  rider   — request ride, estimate, status, cancel, history
  driver  — available rides, accept, decline, status updates, location
  ws      — WebSocket for live ride state and driver location
"""

import math
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, WebSocket, WebSocketDisconnect, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, or_

from app.core.database import get_db
from app.core.security import (
    hash_password,
    verify_password,
    create_access_token,
    create_refresh_token,
    decode_token,
    get_current_user,
    require_rider,
    require_driver,
)
from app.models.user import User
from app.models.driver import Driver
from app.models.vehicle import Vehicle
from app.models.trip import Trip, FareConfig
from app.models.assignment import VehicleAssignment
from app.models.tracking import GPSTracking
from app.schemas.mobile import (
    MobileRegisterRequest,
    MobileLoginRequest,
    MobileTokenResponse,
    MobileRefreshRequest,
    MobileUserProfile,
    MobileFareEstimateRequest,
    MobileFareEstimateResponse,
    MobileRideRequest,
    MobileRideCancelRequest,
    MobileRideStatusUpdate,
    MobileRideResponse,
    MobileRideListResponse,
    MobileDriverSummary,
    MobileDriverLocationUpdate,
)

# ─── Shared helpers (mirrors trips.py logic, no circular import) ───

def _haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    R = 6371
    dlat = math.radians(lat2 - lat1)
    dlng = math.radians(lng2 - lng1)
    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlng / 2) ** 2
    )
    return R * 2 * math.asin(math.sqrt(a))


async def _get_active_fare_config(db: AsyncSession) -> FareConfig:
    result = await db.execute(select(FareConfig).where(FareConfig.is_active == True).limit(1))
    config = result.scalar_one_or_none()
    if not config:
        raise HTTPException(status_code=500, detail="No active fare configuration found")
    return config


def _calculate_fare(distance_km: float, config: FareConfig) -> float:
    fare = config.base_fare + (distance_km * config.per_km_rate)
    return round(max(fare, config.min_fare), 2)


async def _enrich_ride(trip: Trip, db: AsyncSession) -> MobileRideResponse:
    response = MobileRideResponse.model_validate(trip)
    if trip.driver_id:
        dr = await db.execute(select(Driver).where(Driver.id == trip.driver_id))
        driver = dr.scalar_one_or_none()
        if driver:
            response.driver_name = f"{driver.first_name} {driver.last_name}"
    if trip.vehicle_id:
        vr = await db.execute(select(Vehicle).where(Vehicle.id == trip.vehicle_id))
        vehicle = vr.scalar_one_or_none()
        if vehicle:
            response.vehicle_plate = vehicle.plate_number
    return response


async def _get_driver_for_user(user: User, db: AsyncSession) -> Driver:
    """Resolve the Driver record linked to a mobile driver user account."""
    result = await db.execute(select(Driver).where(Driver.user_id == user.id))
    driver = result.scalar_one_or_none()
    if not driver:
        raise HTTPException(
            status_code=404,
            detail="Driver profile not found. Contact support to link your account.",
        )
    return driver


# ─── WebSocket Connection Manager ───

class _MobileConnectionManager:
    """Manages WebSocket connections for ride tracking and driver request feeds."""

    def __init__(self) -> None:
        # ride_id → set of connected WebSockets (riders + assigned driver)
        self.ride_connections: dict[int, set[WebSocket]] = {}
        # Driver-requests feed: all connected drivers waiting for new requests
        self.driver_request_connections: set[WebSocket] = set()

    async def connect_to_ride(self, ride_id: int, ws: WebSocket) -> None:
        await ws.accept()
        self.ride_connections.setdefault(ride_id, set()).add(ws)

    def disconnect_from_ride(self, ride_id: int, ws: WebSocket) -> None:
        connections = self.ride_connections.get(ride_id, set())
        connections.discard(ws)
        if not connections:
            self.ride_connections.pop(ride_id, None)

    async def broadcast_to_ride(self, ride_id: int, data: dict) -> None:
        for ws in list(self.ride_connections.get(ride_id, set())):
            try:
                await ws.send_json(data)
            except Exception:
                self.disconnect_from_ride(ride_id, ws)

    async def connect_driver_requests(self, ws: WebSocket) -> None:
        await ws.accept()
        self.driver_request_connections.add(ws)

    def disconnect_driver_requests(self, ws: WebSocket) -> None:
        self.driver_request_connections.discard(ws)

    async def broadcast_ride_request(self, data: dict) -> None:
        for ws in list(self.driver_request_connections):
            try:
                await ws.send_json(data)
            except Exception:
                self.driver_request_connections.discard(ws)


mobile_ws_manager = _MobileConnectionManager()

VALID_DRIVER_TRANSITIONS = {
    "dispatched": ["driver_en_route", "cancelled"],
    "driver_en_route": ["in_progress", "cancelled"],
    "in_progress": ["completed", "cancelled"],
}

# ─── Routers ───

auth_router = APIRouter(prefix="/mobile/auth", tags=["Mobile — Auth"])
rider_router = APIRouter(prefix="/mobile/rider", tags=["Mobile — Rider"])
driver_router = APIRouter(prefix="/mobile/driver", tags=["Mobile — Driver"])
ws_router = APIRouter(prefix="/mobile/ws", tags=["Mobile — WebSocket"])

# ═══════════════════════════════════════════════════════════════════
#  AUTH
# ═══════════════════════════════════════════════════════════════════


@auth_router.post("/register", response_model=MobileTokenResponse, status_code=201)
async def mobile_register(data: MobileRegisterRequest, db: AsyncSession = Depends(get_db)):
    """
    Register a new mobile account as a rider or driver.

    - **role=rider**: creates a User account only.
    - **role=driver**: creates a User account + a pending Driver profile.
      The driver must complete onboarding (documents, vehicle assignment) via
      the operations portal before they can accept rides.
    """
    existing = await db.execute(select(User).where(User.email == data.email))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Email already registered")

    user = User(
        email=data.email,
        full_name=data.full_name,
        phone=data.phone,
        hashed_password=hash_password(data.password),
        role=data.role,
    )
    db.add(user)
    await db.flush()
    await db.refresh(user)

    driver_id: Optional[int] = None

    if data.role == "driver":
        # Auto-create a pending Driver record linked to this user
        name_parts = data.full_name.strip().split(" ", 1)
        first_name = name_parts[0]
        last_name = name_parts[1] if len(name_parts) > 1 else ""
        driver = Driver(
            first_name=first_name,
            last_name=last_name,
            phone=data.phone or "",
            email=data.email,
            status="pending",
            user_id=user.id,
        )
        db.add(driver)
        await db.flush()
        await db.refresh(driver)
        driver_id = driver.id

    access_token = create_access_token({"sub": str(user.id), "role": user.role})
    refresh_token = create_refresh_token({"sub": str(user.id)})

    profile = MobileUserProfile(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        phone=user.phone,
        role=user.role,
        is_active=user.is_active,
        created_at=user.created_at,
        driver_id=driver_id,
    )
    return MobileTokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        user=profile,
    )


@auth_router.post("/login", response_model=MobileTokenResponse)
async def mobile_login(data: MobileLoginRequest, db: AsyncSession = Depends(get_db)):
    """Login for mobile clients (rider or driver). Returns tokens + user profile."""
    result = await db.execute(select(User).where(User.email == data.email))
    user = result.scalar_one_or_none()

    if not user or not verify_password(data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is deactivated")
    if user.role not in ("rider", "driver"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This login endpoint is for mobile app users only",
        )

    driver_id: Optional[int] = None
    if user.role == "driver":
        dr = await db.execute(select(Driver).where(Driver.user_id == user.id))
        driver = dr.scalar_one_or_none()
        if driver:
            driver_id = driver.id

    access_token = create_access_token({"sub": str(user.id), "role": user.role})
    refresh_token = create_refresh_token({"sub": str(user.id)})

    profile = MobileUserProfile(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        phone=user.phone,
        role=user.role,
        is_active=user.is_active,
        created_at=user.created_at,
        driver_id=driver_id,
    )
    return MobileTokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        user=profile,
    )


@auth_router.post("/refresh", response_model=MobileTokenResponse)
async def mobile_refresh_token(
    data: MobileRefreshRequest, db: AsyncSession = Depends(get_db)
):
    """Refresh access token using a refresh token."""
    payload = decode_token(data.refresh_token)
    if payload.get("type") != "refresh":
        raise HTTPException(status_code=400, detail="Invalid refresh token")

    user_id = payload.get("sub")
    result = await db.execute(select(User).where(User.id == int(user_id)))
    user = result.scalar_one_or_none()
    if not user or not user.is_active:
        raise HTTPException(status_code=401, detail="User not found or inactive")

    driver_id: Optional[int] = None
    if user.role == "driver":
        dr = await db.execute(select(Driver).where(Driver.user_id == user.id))
        driver = dr.scalar_one_or_none()
        if driver:
            driver_id = driver.id

    access_token = create_access_token({"sub": str(user.id), "role": user.role})
    new_refresh_token = create_refresh_token({"sub": str(user.id)})

    profile = MobileUserProfile(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        phone=user.phone,
        role=user.role,
        is_active=user.is_active,
        created_at=user.created_at,
        driver_id=driver_id,
    )
    return MobileTokenResponse(
        access_token=access_token,
        refresh_token=new_refresh_token,
        user=profile,
    )


@auth_router.get("/me", response_model=MobileUserProfile)
async def mobile_get_me(
    current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)
):
    """Return the current user's profile. Works for rider and driver accounts."""
    driver_id: Optional[int] = None
    if current_user.role == "driver":
        dr = await db.execute(select(Driver).where(Driver.user_id == current_user.id))
        driver = dr.scalar_one_or_none()
        if driver:
            driver_id = driver.id

    return MobileUserProfile(
        id=current_user.id,
        email=current_user.email,
        full_name=current_user.full_name,
        phone=current_user.phone,
        role=current_user.role,
        is_active=current_user.is_active,
        created_at=current_user.created_at,
        driver_id=driver_id,
    )


# ═══════════════════════════════════════════════════════════════════
#  RIDER
# ═══════════════════════════════════════════════════════════════════


@rider_router.post("/rides/estimate", response_model=MobileFareEstimateResponse)
async def rider_estimate_fare(
    data: MobileFareEstimateRequest, db: AsyncSession = Depends(get_db)
):
    """Estimate the fare for a ride before requesting. No auth required."""
    config = await _get_active_fare_config(db)
    straight = _haversine_km(
        data.pickup_lat, data.pickup_lng, data.destination_lat, data.destination_lng
    )
    est_distance = round(straight * config.road_factor, 2)
    est_fare = _calculate_fare(est_distance, config)

    return MobileFareEstimateResponse(
        estimated_distance_km=est_distance,
        estimated_fare=est_fare,
        base_fare=config.base_fare,
        per_km_rate=config.per_km_rate,
        min_fare=config.min_fare,
        fare_config_name=config.name,
    )


@rider_router.post("/rides", response_model=MobileRideResponse, status_code=201)
async def rider_request_ride(
    data: MobileRideRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_rider),
):
    """
    Request a new ride. Creates a trip in 'requested' status.
    The first available driver can then accept it.
    """
    config = await _get_active_fare_config(db)
    straight = _haversine_km(
        data.pickup_lat, data.pickup_lng, data.destination_lat, data.destination_lng
    )
    est_distance = round(straight * config.road_factor, 2)
    est_fare = _calculate_fare(est_distance, config)

    trip = Trip(
        rider_name=current_user.full_name,
        rider_phone=current_user.phone,
        pickup_lat=data.pickup_lat,
        pickup_lng=data.pickup_lng,
        pickup_address=data.pickup_address,
        destination_lat=data.destination_lat,
        destination_lng=data.destination_lng,
        destination_address=data.destination_address,
        payment_method=data.payment_method,
        notes=data.notes,
        fare_config_id=config.id,
        estimated_distance_km=est_distance,
        estimated_fare=est_fare,
        created_by="rider",
        created_by_user_id=current_user.id,
        status="requested",
    )
    db.add(trip)
    await db.flush()
    await db.refresh(trip)

    ride = await _enrich_ride(trip, db)

    # Notify connected drivers about the new ride request
    await mobile_ws_manager.broadcast_ride_request(
        {
            "event": "new_ride_request",
            "ride_id": trip.id,
            "pickup_address": trip.pickup_address,
            "pickup_lat": trip.pickup_lat,
            "pickup_lng": trip.pickup_lng,
            "destination_address": trip.destination_address,
            "estimated_fare": trip.estimated_fare,
            "estimated_distance_km": trip.estimated_distance_km,
            "requested_at": trip.requested_at.isoformat() if trip.requested_at else None,
        }
    )

    return ride


@rider_router.get("/rides", response_model=MobileRideListResponse)
async def rider_list_rides(
    status_filter: Optional[str] = Query(None, alias="status"),
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_rider),
):
    """Return the authenticated rider's ride history."""
    query = select(Trip).where(Trip.created_by_user_id == current_user.id)
    if status_filter:
        query = query.where(Trip.status == status_filter)

    from sqlalchemy import func as sqlfunc
    count_q = select(sqlfunc.count()).select_from(query.subquery())
    total = (await db.execute(count_q)).scalar()

    offset = (page - 1) * limit
    result = await db.execute(
        query.order_by(Trip.created_at.desc()).offset(offset).limit(limit)
    )
    trips = result.scalars().all()
    enriched = [await _enrich_ride(t, db) for t in trips]
    return MobileRideListResponse(rides=enriched, total=total)


@rider_router.get("/rides/current", response_model=Optional[MobileRideResponse])
async def rider_current_ride(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_rider),
):
    """Return the rider's current active ride (if any)."""
    result = await db.execute(
        select(Trip)
        .where(
            and_(
                Trip.created_by_user_id == current_user.id,
                Trip.status.notin_(["completed", "cancelled"]),
            )
        )
        .order_by(Trip.created_at.desc())
        .limit(1)
    )
    trip = result.scalar_one_or_none()
    if not trip:
        return None
    return await _enrich_ride(trip, db)


@rider_router.get("/rides/{ride_id}", response_model=MobileRideResponse)
async def rider_get_ride(
    ride_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_rider),
):
    """Get the status and details of a specific ride."""
    result = await db.execute(
        select(Trip).where(
            and_(Trip.id == ride_id, Trip.created_by_user_id == current_user.id)
        )
    )
    trip = result.scalar_one_or_none()
    if not trip:
        raise HTTPException(status_code=404, detail="Ride not found")
    return await _enrich_ride(trip, db)


@rider_router.post("/rides/{ride_id}/cancel", response_model=MobileRideResponse)
async def rider_cancel_ride(
    ride_id: int,
    data: MobileRideCancelRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_rider),
):
    """Cancel an active ride."""
    result = await db.execute(
        select(Trip).where(
            and_(Trip.id == ride_id, Trip.created_by_user_id == current_user.id)
        )
    )
    trip = result.scalar_one_or_none()
    if not trip:
        raise HTTPException(status_code=404, detail="Ride not found")
    if trip.status in ("completed", "cancelled"):
        raise HTTPException(status_code=400, detail=f"Ride is already '{trip.status}'")

    now = datetime.now(timezone.utc)

    # Apply cancellation fee if already dispatched
    if trip.status in ("dispatched", "driver_en_route", "in_progress"):
        config = await _get_active_fare_config(db)
        trip.cancellation_fee = config.cancellation_fee
        # Return vehicle to available
        if trip.vehicle_id:
            vr = await db.execute(select(Vehicle).where(Vehicle.id == trip.vehicle_id))
            vehicle = vr.scalar_one_or_none()
            if vehicle:
                vehicle.status = "assigned"

    trip.status = "cancelled"
    trip.cancelled_at = now
    trip.cancellation_reason = data.cancellation_reason

    await db.flush()
    await db.refresh(trip)

    ride = await _enrich_ride(trip, db)
    await mobile_ws_manager.broadcast_to_ride(
        ride_id,
        {"event": "ride_cancelled", "ride_id": ride_id, "reason": data.cancellation_reason},
    )
    return ride


@rider_router.get("/rides/{ride_id}/driver", response_model=Optional[MobileDriverSummary])
async def rider_get_assigned_driver(
    ride_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_rider),
):
    """
    Return details of the driver assigned to this ride.
    Also includes the driver's last known GPS location (if available).
    """
    result = await db.execute(
        select(Trip).where(
            and_(Trip.id == ride_id, Trip.created_by_user_id == current_user.id)
        )
    )
    trip = result.scalar_one_or_none()
    if not trip:
        raise HTTPException(status_code=404, detail="Ride not found")
    if not trip.driver_id:
        return None

    dr = await db.execute(select(Driver).where(Driver.id == trip.driver_id))
    driver = dr.scalar_one_or_none()
    if not driver:
        return None

    vehicle_plate: Optional[str] = None
    vehicle_make_model: Optional[str] = None
    current_lat: Optional[float] = None
    current_lng: Optional[float] = None

    if trip.vehicle_id:
        vr = await db.execute(select(Vehicle).where(Vehicle.id == trip.vehicle_id))
        vehicle = vr.scalar_one_or_none()
        if vehicle:
            vehicle_plate = vehicle.plate_number
            vehicle_make_model = f"{vehicle.make} {vehicle.model}"

        # Latest GPS position
        gps_result = await db.execute(
            select(GPSTracking)
            .where(GPSTracking.vehicle_id == trip.vehicle_id)
            .order_by(GPSTracking.timestamp.desc())
            .limit(1)
        )
        gps = gps_result.scalar_one_or_none()
        if gps:
            current_lat = gps.latitude
            current_lng = gps.longitude

    return MobileDriverSummary(
        driver_id=driver.id,
        full_name=f"{driver.first_name} {driver.last_name}",
        phone=driver.phone,
        vehicle_plate=vehicle_plate,
        vehicle_make_model=vehicle_make_model,
        average_rating=driver.average_rating,
        total_trips=driver.total_trips,
        current_lat=current_lat,
        current_lng=current_lng,
    )


# ═══════════════════════════════════════════════════════════════════
#  DRIVER
# ═══════════════════════════════════════════════════════════════════


@driver_router.get("/rides/available", response_model=list[MobileRideResponse])
async def driver_available_rides(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_driver),
):
    """
    Return all open ride requests (status='requested') that a driver can accept.
    The driver must be active with an active vehicle assignment.
    """
    driver = await _get_driver_for_user(current_user, db)
    if driver.status != "active":
        raise HTTPException(
            status_code=403,
            detail=f"Your driver account is '{driver.status}'. Only active drivers can see ride requests.",
        )

    result = await db.execute(
        select(Trip)
        .where(Trip.status == "requested")
        .order_by(Trip.requested_at.asc())
    )
    trips = result.scalars().all()
    return [await _enrich_ride(t, db) for t in trips]


@driver_router.post("/rides/{ride_id}/accept", response_model=MobileRideResponse)
async def driver_accept_ride(
    ride_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_driver),
):
    """
    Accept a requested ride. Assigns this driver and their active vehicle to the trip.
    Requires: active driver status + active vehicle assignment.
    """
    driver = await _get_driver_for_user(current_user, db)
    if driver.status != "active":
        raise HTTPException(
            status_code=403,
            detail=f"Your driver account is '{driver.status}'. Only active drivers can accept rides.",
        )

    # Check the ride exists and is still open
    trip_result = await db.execute(select(Trip).where(Trip.id == ride_id))
    trip = trip_result.scalar_one_or_none()
    if not trip:
        raise HTTPException(status_code=404, detail="Ride not found")
    if trip.status != "requested":
        raise HTTPException(
            status_code=409, detail=f"Ride is no longer available (status: '{trip.status}')"
        )

    # Resolve active vehicle assignment for this driver
    assign_result = await db.execute(
        select(VehicleAssignment).where(
            and_(
                VehicleAssignment.driver_id == driver.id,
                VehicleAssignment.is_active == True,
            )
        )
    )
    assignment = assign_result.scalar_one_or_none()
    if not assignment:
        raise HTTPException(
            status_code=400,
            detail="No active vehicle assignment found. Contact the operations team to assign you a vehicle.",
        )

    veh_result = await db.execute(select(Vehicle).where(Vehicle.id == assignment.vehicle_id))
    vehicle = veh_result.scalar_one_or_none()
    if not vehicle or vehicle.status != "assigned":
        raise HTTPException(
            status_code=400,
            detail=f"Vehicle is '{vehicle.status if vehicle else 'not found'}'. Must be 'assigned' to accept rides.",
        )

    if vehicle.current_soc is not None and vehicle.current_soc < 20:
        raise HTTPException(
            status_code=400,
            detail=f"Vehicle battery too low ({vehicle.current_soc}%). Minimum 20% required.",
        )

    # Assign driver + vehicle and advance status
    trip.driver_id = driver.id
    trip.vehicle_id = vehicle.id
    trip.status = "dispatched"
    trip.dispatched_at = datetime.now(timezone.utc)
    vehicle.status = "in_service"

    await db.flush()
    await db.refresh(trip)

    ride = await _enrich_ride(trip, db)
    await mobile_ws_manager.broadcast_to_ride(
        ride_id,
        {
            "event": "driver_accepted",
            "ride_id": ride_id,
            "driver_id": driver.id,
            "driver_name": f"{driver.first_name} {driver.last_name}",
            "vehicle_plate": vehicle.plate_number,
        },
    )
    return ride


@driver_router.post("/rides/{ride_id}/decline")
async def driver_decline_ride(
    ride_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_driver),
):
    """
    Decline a ride request. The ride remains in 'requested' status
    for another driver to accept.
    """
    await _get_driver_for_user(current_user, db)

    trip_result = await db.execute(select(Trip).where(Trip.id == ride_id))
    trip = trip_result.scalar_one_or_none()
    if not trip:
        raise HTTPException(status_code=404, detail="Ride not found")
    if trip.status != "requested":
        raise HTTPException(status_code=409, detail=f"Ride status is '{trip.status}', cannot decline")

    return {"message": "Ride declined", "ride_id": ride_id}


@driver_router.post("/rides/{ride_id}/status", response_model=MobileRideResponse)
async def driver_update_ride_status(
    ride_id: int,
    data: MobileRideStatusUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_driver),
):
    """
    Advance the active ride through its lifecycle:
    dispatched → driver_en_route → in_progress → completed
    """
    driver = await _get_driver_for_user(current_user, db)

    result = await db.execute(
        select(Trip).where(and_(Trip.id == ride_id, Trip.driver_id == driver.id))
    )
    trip = result.scalar_one_or_none()
    if not trip:
        raise HTTPException(status_code=404, detail="Ride not found or not assigned to you")

    allowed = VALID_DRIVER_TRANSITIONS.get(trip.status, [])
    if data.status not in allowed:
        raise HTTPException(
            status_code=400,
            detail=f"Cannot transition from '{trip.status}' to '{data.status}'. Allowed: {allowed}",
        )

    now = datetime.now(timezone.utc)

    if data.status == "driver_en_route":
        trip.status = "driver_en_route"
        trip.driver_en_route_at = now

    elif data.status == "in_progress":
        trip.status = "in_progress"
        trip.started_at = now

    elif data.status == "completed":
        trip.status = "completed"
        trip.completed_at = now

        trip.actual_distance_km = (
            data.actual_distance_km if data.actual_distance_km else trip.estimated_distance_km
        )
        config = await _get_active_fare_config(db)
        trip.actual_fare = _calculate_fare(trip.actual_distance_km, config)

        if trip.vehicle_id:
            vr = await db.execute(select(Vehicle).where(Vehicle.id == trip.vehicle_id))
            vehicle = vr.scalar_one_or_none()
            if vehicle:
                vehicle.status = "assigned"

        driver.total_trips += 1
        driver.total_distance_km += trip.actual_distance_km or 0

    await db.flush()
    await db.refresh(trip)

    ride = await _enrich_ride(trip, db)
    await mobile_ws_manager.broadcast_to_ride(
        ride_id,
        {"event": "status_changed", "ride_id": ride_id, "status": trip.status},
    )
    return ride


@driver_router.post("/location")
async def driver_update_location(
    data: MobileDriverLocationUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_driver),
):
    """
    Update the driver's current GPS location.
    Stores a GPS tracking entry against the driver's active vehicle.
    Also broadcasts the location to any riders tracking an active ride with this driver.
    """
    driver = await _get_driver_for_user(current_user, db)

    # Find active vehicle assignment
    assign_result = await db.execute(
        select(VehicleAssignment).where(
            and_(
                VehicleAssignment.driver_id == driver.id,
                VehicleAssignment.is_active == True,
            )
        )
    )
    assignment = assign_result.scalar_one_or_none()

    if assignment:
        gps = GPSTracking(
            vehicle_id=assignment.vehicle_id,
            latitude=data.latitude,
            longitude=data.longitude,
            heading=data.heading,
            speed_kmh=data.speed_kmh,
            accuracy_meters=data.accuracy_meters,
            source="gps",
            timestamp=datetime.now(timezone.utc),
        )
        db.add(gps)
        await db.flush()

        # Broadcast to any active ride being tracked by a rider
        active_trip_result = await db.execute(
            select(Trip).where(
                and_(
                    Trip.driver_id == driver.id,
                    Trip.status.notin_(["completed", "cancelled", "requested"]),
                )
            )
        )
        active_trip = active_trip_result.scalar_one_or_none()
        if active_trip:
            await mobile_ws_manager.broadcast_to_ride(
                active_trip.id,
                {
                    "event": "driver_location",
                    "ride_id": active_trip.id,
                    "latitude": data.latitude,
                    "longitude": data.longitude,
                    "heading": data.heading,
                    "speed_kmh": data.speed_kmh,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                },
            )

    return {"message": "Location updated", "stored": assignment is not None}


@driver_router.get("/rides", response_model=MobileRideListResponse)
async def driver_list_rides(
    status_filter: Optional[str] = Query(None, alias="status"),
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_driver),
):
    """Return this driver's ride history."""
    driver = await _get_driver_for_user(current_user, db)

    query = select(Trip).where(Trip.driver_id == driver.id)
    if status_filter:
        query = query.where(Trip.status == status_filter)

    from sqlalchemy import func as sqlfunc
    count_q = select(sqlfunc.count()).select_from(query.subquery())
    total = (await db.execute(count_q)).scalar()

    offset = (page - 1) * limit
    result = await db.execute(
        query.order_by(Trip.created_at.desc()).offset(offset).limit(limit)
    )
    trips = result.scalars().all()
    enriched = [await _enrich_ride(t, db) for t in trips]
    return MobileRideListResponse(rides=enriched, total=total)


@driver_router.get("/rides/current", response_model=Optional[MobileRideResponse])
async def driver_current_ride(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_driver),
):
    """Return the driver's current active trip (if any)."""
    driver = await _get_driver_for_user(current_user, db)

    result = await db.execute(
        select(Trip)
        .where(
            and_(
                Trip.driver_id == driver.id,
                Trip.status.notin_(["completed", "cancelled"]),
            )
        )
        .order_by(Trip.created_at.desc())
        .limit(1)
    )
    trip = result.scalar_one_or_none()
    if not trip:
        return None
    return await _enrich_ride(trip, db)


# ═══════════════════════════════════════════════════════════════════
#  WEBSOCKET
# ═══════════════════════════════════════════════════════════════════


@ws_router.websocket("/ride/{ride_id}")
async def ws_ride_tracking(
    ride_id: int,
    websocket: WebSocket,
    token: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
):
    """
    WebSocket endpoint for live ride state updates.

    Connect as rider or driver to receive:
    - ``driver_location``  — driver GPS updates (pushed when driver calls POST /driver/location)
    - ``status_changed``   — ride status transitions
    - ``driver_accepted``  — driver has accepted the ride
    - ``ride_cancelled``   — ride was cancelled

    **Authentication**: Pass the JWT access token as a query parameter:
    ``ws://.../mobile/ws/ride/{ride_id}?token=<access_token>``

    The connection is kept open until the client disconnects or the ride ends.
    """
    # Validate token
    if not token:
        await websocket.close(code=4001, reason="Token required")
        return

    try:
        payload = decode_token(token)
        if payload.get("type") != "access":
            await websocket.close(code=4001, reason="Invalid token type")
            return
        user_id = int(payload.get("sub"))
    except HTTPException:
        await websocket.close(code=4001, reason="Invalid token")
        return

    # Verify ride access (rider owns it or driver is assigned)
    result = await db.execute(select(Trip).where(Trip.id == ride_id))
    trip = result.scalar_one_or_none()
    if not trip:
        await websocket.close(code=4004, reason="Ride not found")
        return

    # Resolve access: the rider who requested the trip OR the assigned driver's user
    has_access = trip.created_by_user_id == user_id
    if not has_access and trip.driver_id:
        dr = await db.execute(select(Driver).where(Driver.id == trip.driver_id))
        driver = dr.scalar_one_or_none()
        if driver and driver.user_id == user_id:
            has_access = True

    if not has_access:
        await websocket.close(code=4003, reason="Access denied")
        return

    await mobile_ws_manager.connect_to_ride(ride_id, websocket)
    try:
        # Send current ride state immediately on connect
        ride = await _enrich_ride(trip, db)
        await websocket.send_json(
            {"event": "ride_state", "ride": ride.model_dump(mode="json")}
        )
        # Keep connection alive — updates are pushed by other endpoints
        while True:
            # Client can send pings; we just discard them
            await websocket.receive_text()
    except WebSocketDisconnect:
        mobile_ws_manager.disconnect_from_ride(ride_id, websocket)


@ws_router.websocket("/driver/requests")
async def ws_driver_requests(
    websocket: WebSocket,
    token: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
):
    """
    WebSocket endpoint for drivers to receive live ride request notifications.

    When a rider requests a new ride, all connected drivers receive a
    ``new_ride_request`` event so they can decide to accept it.

    **Authentication**: Pass the JWT access token as a query parameter:
    ``ws://.../mobile/ws/driver/requests?token=<access_token>``
    """
    if not token:
        await websocket.close(code=4001, reason="Token required")
        return

    try:
        payload = decode_token(token)
        if payload.get("type") != "access":
            await websocket.close(code=4001, reason="Invalid token type")
            return
        if payload.get("role") != "driver":
            await websocket.close(code=4003, reason="Driver role required")
            return
    except HTTPException:
        await websocket.close(code=4001, reason="Invalid token")
        return

    await mobile_ws_manager.connect_driver_requests(websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        mobile_ws_manager.disconnect_driver_requests(websocket)
