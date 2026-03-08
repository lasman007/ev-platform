"""GPS Tracking endpoints — real-time positions, history, geofencing."""

from fastapi import APIRouter, Depends, HTTPException, Query, WebSocket, WebSocketDisconnect
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, desc
from datetime import datetime, timedelta, timezone
from typing import Optional
import json
import asyncio

from app.core.database import get_db, async_session
from app.core.security import require_supervisor, require_fleet_manager
from app.models.tracking import GPSTracking, Geofence, GeofenceAlert
from app.models.vehicle import Vehicle
from app.models.driver import Driver
from app.schemas.tracking import (
    GPSDataPoint, GPSResponse, VehicleLocation,
    GeofenceCreate, GeofenceResponse, FleetOverview,
)

router = APIRouter(prefix="/tracking", tags=["GPS Tracking"])


# --- GPS Data Ingestion ---

@router.post("/gps", status_code=201)
async def ingest_gps_data(
    data: GPSDataPoint,
    db: AsyncSession = Depends(get_db),
):
    """Receive GPS data from vehicle trackers. Called by IoT devices."""
    # Verify vehicle exists
    result = await db.execute(select(Vehicle).where(Vehicle.id == data.vehicle_id))
    vehicle = result.scalar_one_or_none()
    if not vehicle:
        raise HTTPException(status_code=404, detail="Vehicle not found")

    # Store GPS point
    gps_record = GPSTracking(**data.model_dump())
    db.add(gps_record)

    # Update vehicle's current SoC if provided
    if data.soc_percent is not None:
        vehicle.current_soc = data.soc_percent
    if data.odometer_km is not None:
        vehicle.current_mileage_km = data.odometer_km
    if data.is_charging:
        vehicle.status = "charging"

    await db.flush()
    return {"status": "ok", "id": gps_record.id}


@router.post("/gps/batch", status_code=201)
async def ingest_gps_batch(
    data: list[GPSDataPoint],
    db: AsyncSession = Depends(get_db),
):
    """Batch GPS ingestion for multiple vehicles."""
    records = []
    for point in data:
        record = GPSTracking(**point.model_dump())
        db.add(record)
        records.append(record)

    await db.flush()
    return {"status": "ok", "count": len(records)}


# --- Fleet Location ---

@router.get("/fleet/locations", response_model=list[VehicleLocation])
async def get_fleet_locations(
    db: AsyncSession = Depends(get_db),
    _user=Depends(require_supervisor),
):
    """Get the latest location for every vehicle in the fleet."""
    # Subquery: latest GPS record per vehicle
    latest_gps = (
        select(
            GPSTracking.vehicle_id,
            func.max(GPSTracking.timestamp).label("max_ts"),
        )
        .group_by(GPSTracking.vehicle_id)
        .subquery()
    )

    result = await db.execute(
        select(GPSTracking, Vehicle)
        .join(latest_gps, (
            (GPSTracking.vehicle_id == latest_gps.c.vehicle_id) &
            (GPSTracking.timestamp == latest_gps.c.max_ts)
        ))
        .join(Vehicle, Vehicle.id == GPSTracking.vehicle_id)
    )

    locations = []
    for gps, vehicle in result.all():
        # Fetch assigned driver name
        driver_name = None
        if vehicle.assigned_driver_id:
            dr = await db.execute(
                select(Driver).where(Driver.id == vehicle.assigned_driver_id)
            )
            driver = dr.scalar_one_or_none()
            if driver:
                driver_name = f"{driver.first_name} {driver.last_name}"

        locations.append(VehicleLocation(
            vehicle_id=vehicle.id,
            plate_number=vehicle.plate_number,
            make=vehicle.make,
            model=vehicle.model,
            status=vehicle.status,
            latitude=gps.latitude,
            longitude=gps.longitude,
            speed_kmh=gps.speed_kmh,
            soc_percent=gps.soc_percent,
            heading=gps.heading,
            is_charging=gps.is_charging or False,
            driver_name=driver_name,
            last_update=gps.timestamp,
        ))

    return locations


# --- Vehicle History ---

@router.get("/vehicle/{vehicle_id}/history", response_model=list[GPSResponse])
async def get_vehicle_history(
    vehicle_id: int,
    start: Optional[datetime] = Query(None),
    end: Optional[datetime] = Query(None),
    limit: int = Query(500, le=5000),
    db: AsyncSession = Depends(get_db),
    _user=Depends(require_supervisor),
):
    """Get historical GPS trail for a specific vehicle."""
    query = select(GPSTracking).where(GPSTracking.vehicle_id == vehicle_id)

    if start:
        query = query.where(GPSTracking.timestamp >= start)
    if end:
        query = query.where(GPSTracking.timestamp <= end)

    query = query.order_by(desc(GPSTracking.timestamp)).limit(limit)
    result = await db.execute(query)
    return result.scalars().all()


# --- Fleet Overview ---

@router.get("/fleet/overview", response_model=FleetOverview)
async def fleet_overview(
    db: AsyncSession = Depends(get_db),
    _user=Depends(require_supervisor),
):
    """Dashboard overview — key fleet metrics."""
    vehicles = (await db.execute(select(Vehicle))).scalars().all()
    drivers = (await db.execute(select(Driver))).scalars().all()

    # Today's alerts
    today_start = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0)
    alerts_result = await db.execute(
        select(func.count(GeofenceAlert.id)).where(GeofenceAlert.timestamp >= today_start)
    )
    alerts_today = alerts_result.scalar() or 0

    soc_values = [v.current_soc for v in vehicles if v.current_soc is not None]

    status_map = {}
    for v in vehicles:
        status_map[v.status] = status_map.get(v.status, 0) + 1

    return FleetOverview(
        total_vehicles=len(vehicles),
        vehicles_in_service=status_map.get("in_service", 0),
        vehicles_charging=status_map.get("charging", 0),
        vehicles_available=status_map.get("available", 0),
        vehicles_maintenance=status_map.get("maintenance", 0),
        average_fleet_soc=round(sum(soc_values) / len(soc_values), 1) if soc_values else None,
        total_drivers=len(drivers),
        active_drivers=sum(1 for d in drivers if d.status == "active"),
        alerts_today=alerts_today,
    )


# --- Geofencing ---

@router.post("/geofences", response_model=GeofenceResponse, status_code=201)
async def create_geofence(
    data: GeofenceCreate,
    db: AsyncSession = Depends(get_db),
    _user=Depends(require_fleet_manager),
):
    geofence = Geofence(**data.model_dump())
    db.add(geofence)
    await db.flush()
    await db.refresh(geofence)
    return geofence


@router.get("/geofences", response_model=list[GeofenceResponse])
async def list_geofences(
    db: AsyncSession = Depends(get_db),
    _user=Depends(require_supervisor),
):
    result = await db.execute(select(Geofence).where(Geofence.is_active == True))
    return result.scalars().all()


# --- WebSocket for real-time tracking ---

class ConnectionManager:
    """Manages WebSocket connections for live tracking."""

    def __init__(self):
        self.active_connections: list[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket):
        self.active_connections.remove(websocket)

    async def broadcast(self, message: dict):
        for connection in self.active_connections:
            try:
                await connection.send_json(message)
            except Exception:
                pass


ws_manager = ConnectionManager()


@router.websocket("/ws/fleet")
async def websocket_fleet_tracking(websocket: WebSocket):
    """WebSocket endpoint for real-time fleet position updates."""
    await ws_manager.connect(websocket)
    try:
        while True:
            # Fetch latest positions every N seconds
            async with async_session() as db:
                latest_gps = (
                    select(
                        GPSTracking.vehicle_id,
                        func.max(GPSTracking.timestamp).label("max_ts"),
                    )
                    .group_by(GPSTracking.vehicle_id)
                    .subquery()
                )

                result = await db.execute(
                    select(GPSTracking, Vehicle)
                    .join(latest_gps, (
                        (GPSTracking.vehicle_id == latest_gps.c.vehicle_id) &
                        (GPSTracking.timestamp == latest_gps.c.max_ts)
                    ))
                    .join(Vehicle, Vehicle.id == GPSTracking.vehicle_id)
                )

                locations = []
                for gps, vehicle in result.all():
                    locations.append({
                        "vehicle_id": vehicle.id,
                        "plate_number": vehicle.plate_number,
                        "status": vehicle.status,
                        "lat": gps.latitude,
                        "lng": gps.longitude,
                        "speed": gps.speed_kmh,
                        "soc": gps.soc_percent,
                        "heading": gps.heading,
                        "charging": gps.is_charging,
                        "timestamp": gps.timestamp.isoformat() if gps.timestamp else None,
                    })

                await websocket.send_json({"type": "fleet_update", "vehicles": locations})

            await asyncio.sleep(10)  # Update interval

    except WebSocketDisconnect:
        ws_manager.disconnect(websocket)
