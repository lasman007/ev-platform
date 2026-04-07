"""Trip management endpoints — create, dispatch, status transitions, cancel."""

import math
from datetime import datetime, timezone, timedelta
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_
from app.core.database import get_db
from app.core.security import get_current_user, require_fleet_manager, require_supervisor
from app.models.trip import Trip, FareConfig
from app.models.vehicle import Vehicle
from app.models.driver import Driver
from app.models.vehicle_assignment import VehicleAssignment
from app.models.tracking import GPSTracking
from app.models.user import User
from app.schemas.trip import (
    TripCreate, TripDispatch, TripCancel, TripStatusUpdate,
    TripResponse, TripListResponse, TripStats,
    FareConfigCreate, FareConfigResponse,
    FareEstimateRequest, FareEstimateResponse,
    EligibleDriver,
)

router = APIRouter(prefix="/trips", tags=["Trips"])


# ─── Helpers ───

def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Calculate straight-line distance between two GPS points in km."""
    R = 6371
    dlat = math.radians(lat2 - lat1)
    dlng = math.radians(lng2 - lng1)
    a = math.sin(dlat / 2) ** 2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlng / 2) ** 2
    return R * 2 * math.asin(math.sqrt(a))


async def get_active_fare_config(db: AsyncSession) -> FareConfig:
    result = await db.execute(select(FareConfig).where(FareConfig.is_active == True).limit(1))
    config = result.scalar_one_or_none()
    if not config:
        raise HTTPException(status_code=500, detail="No active fare configuration found")
    return config


def calculate_fare(distance_km: float, config: FareConfig) -> float:
    fare = config.base_fare + (distance_km * config.per_km_rate)
    return round(max(fare, config.min_fare), 2)


async def enrich_trip(trip: Trip, db: AsyncSession) -> TripResponse:
    response = TripResponse.model_validate(trip)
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


# ─── Fare Config ───

@router.post("/fare-config", response_model=FareConfigResponse, status_code=201)
async def create_fare_config(
    data: FareConfigCreate,
    db: AsyncSession = Depends(get_db),
    _user=Depends(require_fleet_manager),
):
    # Deactivate existing configs
    existing = await db.execute(select(FareConfig).where(FareConfig.is_active == True))
    for config in existing.scalars().all():
        config.is_active = False

    config = FareConfig(**data.model_dump(), is_active=True)
    db.add(config)
    await db.flush()
    await db.refresh(config)
    return config


@router.get("/fare-config", response_model=FareConfigResponse)
async def get_fare_config(db: AsyncSession = Depends(get_db)):
    return await get_active_fare_config(db)


# ─── Fare Estimate (public — used by rider app) ───

@router.post("/estimate-fare", response_model=FareEstimateResponse)
async def estimate_fare(data: FareEstimateRequest, db: AsyncSession = Depends(get_db)):
    config = await get_active_fare_config(db)
    straight_distance = haversine_km(data.pickup_lat, data.pickup_lng, data.destination_lat, data.destination_lng)
    est_distance = round(straight_distance * config.road_factor, 2)
    est_fare = calculate_fare(est_distance, config)

    return FareEstimateResponse(
        estimated_distance_km=est_distance,
        estimated_fare=est_fare,
        base_fare=config.base_fare,
        per_km_rate=config.per_km_rate,
        min_fare=config.min_fare,
        fare_config_name=config.name,
    )


# ─── Eligible Drivers (auto-suggest) ───

@router.post("/eligible-drivers", response_model=list[EligibleDriver])
async def get_eligible_drivers(
    data: FareEstimateRequest,
    db: AsyncSession = Depends(get_db),
):
    """
    Find drivers eligible for a trip. Returns assigned drivers with 
    SoC > 20%, sorted by distance to pickup.
    """
    # Get all active assignments where vehicle is 'assigned' (not already on a trip)
    assignments = await db.execute(
        select(VehicleAssignment, Vehicle, Driver)
        .join(Vehicle, Vehicle.id == VehicleAssignment.vehicle_id)
        .join(Driver, Driver.id == VehicleAssignment.driver_id)
        .where(
            and_(
                VehicleAssignment.is_active == True,
                Vehicle.status == "assigned",
                Driver.status == "active",
            )
        )
    )

    eligible = []
    for assignment, vehicle, driver in assignments.all():
        # Skip vehicles with low battery
        if vehicle.current_soc is not None and vehicle.current_soc < 20:
            continue

        # Calculate distance from vehicle's last known position to pickup
        distance = None
        last_gps = await db.execute(
            select(GPSTracking)
            .where(GPSTracking.vehicle_id == vehicle.id)
            .order_by(GPSTracking.timestamp.desc())
            .limit(1)
        )
        gps = last_gps.scalar_one_or_none()
        if gps:
            distance = round(haversine_km(gps.latitude, gps.longitude, data.pickup_lat, data.pickup_lng), 2)

        eligible.append(EligibleDriver(
            driver_id=driver.id,
            driver_name=f"{driver.first_name} {driver.last_name}",
            vehicle_id=vehicle.id,
            vehicle_plate=vehicle.plate_number,
            vehicle_make_model=f"{vehicle.make} {vehicle.model}",
            current_soc=vehicle.current_soc,
            distance_to_pickup_km=distance,
        ))

    # Sort by distance (nearest first), None distances go last
    eligible.sort(key=lambda d: d.distance_to_pickup_km if d.distance_to_pickup_km is not None else 9999)
    return eligible


# ─── Create Trip (operator dispatch) ───

@router.post("/", response_model=TripResponse, status_code=201)
async def create_trip(
    data: TripCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_supervisor),
):
    """Create a trip from the dashboard. Optionally assign a driver immediately."""
    config = await get_active_fare_config(db)
    straight_distance = haversine_km(data.pickup_lat, data.pickup_lng, data.destination_lat, data.destination_lng)
    est_distance = round(straight_distance * config.road_factor, 2)
    est_fare = calculate_fare(est_distance, config)

    trip = Trip(
        rider_name=data.rider_name,
        rider_phone=data.rider_phone,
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
        created_by="operator",
        created_by_user_id=current_user.id,
        status="requested",
    )
    db.add(trip)
    await db.flush()

    # If driver pre-assigned, dispatch immediately
    if data.driver_id:
        trip = await _dispatch_trip(trip, data.driver_id, db)

    await db.refresh(trip)
    return await enrich_trip(trip, db)


# ─── Rider Request (public endpoint) ───

@router.post("/rider-request", response_model=TripResponse, status_code=201)
async def rider_request_trip(data: TripCreate, db: AsyncSession = Depends(get_db)):
    """
    Public endpoint for rider trip requests. No auth required for now.
    Creates trip in 'requested' status — operator or auto-dispatch assigns driver.
    """
    config = await get_active_fare_config(db)
    straight_distance = haversine_km(data.pickup_lat, data.pickup_lng, data.destination_lat, data.destination_lng)
    est_distance = round(straight_distance * config.road_factor, 2)
    est_fare = calculate_fare(est_distance, config)

    trip = Trip(
        rider_name=data.rider_name,
        rider_phone=data.rider_phone,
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
        status="requested",
    )
    db.add(trip)
    await db.flush()
    await db.refresh(trip)
    return await enrich_trip(trip, db)


# ─── Dispatch (assign driver to trip) ───

async def _dispatch_trip(trip: Trip, driver_id: int, db: AsyncSession) -> Trip:
    """Internal: assign a driver/vehicle to a trip."""
    if trip.status not in ("requested",):
        raise HTTPException(status_code=400, detail=f"Cannot dispatch trip with status '{trip.status}'")

    # Validate driver has an active assignment
    assignment = await db.execute(
        select(VehicleAssignment)
        .where(and_(VehicleAssignment.driver_id == driver_id, VehicleAssignment.is_active == True))
    )
    active_assignment = assignment.scalar_one_or_none()
    if not active_assignment:
        raise HTTPException(status_code=400, detail="Driver does not have an active vehicle assignment")

    # Validate vehicle is available (assigned, not already on a trip)
    vehicle = await db.execute(select(Vehicle).where(Vehicle.id == active_assignment.vehicle_id))
    v = vehicle.scalar_one_or_none()
    if not v or v.status != "assigned":
        raise HTTPException(status_code=400, detail=f"Vehicle is '{v.status if v else 'not found'}', must be 'assigned'")

    # Validate driver is active
    driver = await db.execute(select(Driver).where(Driver.id == driver_id))
    d = driver.scalar_one_or_none()
    if not d or d.status != "active":
        raise HTTPException(status_code=400, detail="Driver is not active")

    # Check SoC
    if v.current_soc is not None and v.current_soc < 20:
        raise HTTPException(status_code=400, detail=f"Vehicle battery too low ({v.current_soc}%). Minimum 20% required.")

    # Assign
    trip.driver_id = d.id
    trip.vehicle_id = v.id
    trip.status = "dispatched"
    trip.dispatched_at = datetime.now(timezone.utc)

    # Update vehicle status
    v.status = "in_service"

    await db.flush()
    return trip


@router.put("/{trip_id}/dispatch", response_model=TripResponse)
async def dispatch_trip(
    trip_id: int,
    data: TripDispatch,
    db: AsyncSession = Depends(get_db),
    _user=Depends(require_supervisor),
):
    """Assign a driver to a requested trip."""
    result = await db.execute(select(Trip).where(Trip.id == trip_id))
    trip = result.scalar_one_or_none()
    if not trip:
        raise HTTPException(status_code=404, detail="Trip not found")

    trip = await _dispatch_trip(trip, data.driver_id, db)
    await db.refresh(trip)
    return await enrich_trip(trip, db)


# ─── Status Transitions ───

VALID_TRANSITIONS = {
    "dispatched": ["driver_en_route", "cancelled"],
    "driver_en_route": ["in_progress", "cancelled"],
    "in_progress": ["completed", "cancelled"],
}


@router.put("/{trip_id}/status", response_model=TripResponse)
async def update_trip_status(
    trip_id: int,
    data: TripStatusUpdate,
    db: AsyncSession = Depends(get_db),
):
    """Advance trip to next status. Can be called by driver app or operator."""
    result = await db.execute(select(Trip).where(Trip.id == trip_id))
    trip = result.scalar_one_or_none()
    if not trip:
        raise HTTPException(status_code=404, detail="Trip not found")

    allowed = VALID_TRANSITIONS.get(trip.status, [])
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

        # Calculate final fare
        if data.actual_distance_km:
            trip.actual_distance_km = data.actual_distance_km
        else:
            trip.actual_distance_km = trip.estimated_distance_km

        config = await get_active_fare_config(db)
        trip.actual_fare = calculate_fare(trip.actual_distance_km, config)

        # Return vehicle to 'assigned' status
        if trip.vehicle_id:
            vr = await db.execute(select(Vehicle).where(Vehicle.id == trip.vehicle_id))
            vehicle = vr.scalar_one_or_none()
            if vehicle:
                vehicle.status = "assigned"

        # Update driver stats
        if trip.driver_id:
            dr = await db.execute(select(Driver).where(Driver.id == trip.driver_id))
            driver = dr.scalar_one_or_none()
            if driver:
                driver.total_trips += 1
                driver.total_distance_km += trip.actual_distance_km or 0

    await db.flush()
    await db.refresh(trip)
    return await enrich_trip(trip, db)


# ─── Cancel ───

@router.put("/{trip_id}/cancel", response_model=TripResponse)
async def cancel_trip(
    trip_id: int,
    data: TripCancel,
    db: AsyncSession = Depends(get_db),
):
    """Cancel a trip at any stage before completion."""
    result = await db.execute(select(Trip).where(Trip.id == trip_id))
    trip = result.scalar_one_or_none()
    if not trip:
        raise HTTPException(status_code=404, detail="Trip not found")

    if trip.status in ("completed", "cancelled"):
        raise HTTPException(status_code=400, detail=f"Trip is already '{trip.status}'")

    now = datetime.now(timezone.utc)

    # Apply cancellation fee if trip was already dispatched
    if trip.status in ("dispatched", "driver_en_route", "in_progress"):
        config = await get_active_fare_config(db)
        trip.cancellation_fee = config.cancellation_fee

        # Return vehicle to 'assigned'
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
    return await enrich_trip(trip, db)


# ─── List & Query ───

@router.get("/", response_model=TripListResponse)
async def list_trips(
    status: str = Query(None),
    skip: int = 0,
    limit: int = 50,
    db: AsyncSession = Depends(get_db),
    _user=Depends(require_supervisor),
):
    query = select(Trip)
    if status:
        query = query.where(Trip.status == status)

    count_q = select(func.count()).select_from(query.subquery())
    total = (await db.execute(count_q)).scalar()

    result = await db.execute(query.order_by(Trip.created_at.desc()).offset(skip).limit(limit))
    trips = result.scalars().all()

    enriched = [await enrich_trip(t, db) for t in trips]
    return TripListResponse(trips=enriched, total=total)


@router.get("/active", response_model=list[TripResponse])
async def list_active_trips(
    db: AsyncSession = Depends(get_db),
    _user=Depends(require_supervisor),
):
    """Get all trips that are not completed or cancelled."""
    result = await db.execute(
        select(Trip)
        .where(Trip.status.notin_(["completed", "cancelled"]))
        .order_by(Trip.created_at.desc())
    )
    trips = result.scalars().all()
    return [await enrich_trip(t, db) for t in trips]


@router.get("/stats", response_model=TripStats)
async def trip_stats(
    db: AsyncSession = Depends(get_db),
    _user=Depends(require_supervisor),
):
    all_trips = (await db.execute(select(Trip))).scalars().all()

    today_start = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    completed_today = [t for t in all_trips if t.status == "completed" and t.completed_at and t.completed_at >= today_start]
    cancelled_today = [t for t in all_trips if t.status == "cancelled" and t.cancelled_at and t.cancelled_at >= today_start]
    revenue_today = sum(t.actual_fare or 0 for t in completed_today)

    status_counts = {}
    for t in all_trips:
        status_counts[t.status] = status_counts.get(t.status, 0) + 1

    return TripStats(
        total_trips=len(all_trips),
        requested=status_counts.get("requested", 0),
        dispatched=status_counts.get("dispatched", 0) + status_counts.get("driver_en_route", 0),
        in_progress=status_counts.get("in_progress", 0),
        completed_today=len(completed_today),
        cancelled_today=len(cancelled_today),
        revenue_today=round(revenue_today, 2),
    )


@router.get("/{trip_id}", response_model=TripResponse)
async def get_trip(
    trip_id: int,
    db: AsyncSession = Depends(get_db),
):
    """Get trip details. Public — used by rider app to track trip."""
    result = await db.execute(select(Trip).where(Trip.id == trip_id))
    trip = result.scalar_one_or_none()
    if not trip:
        raise HTTPException(status_code=404, detail="Trip not found")
    return await enrich_trip(trip, db)
