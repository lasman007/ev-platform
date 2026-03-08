"""Vehicle management endpoints — CRUD + fleet stats."""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from app.core.database import get_db
from app.core.security import require_supervisor, require_fleet_manager
from app.models.vehicle import Vehicle
from app.schemas.vehicle import (
    VehicleCreate, VehicleUpdate, VehicleResponse,
    VehicleListResponse, VehicleStats,
)

router = APIRouter(prefix="/vehicles", tags=["Vehicles"])


@router.post("/", response_model=VehicleResponse, status_code=201)
async def create_vehicle(
    data: VehicleCreate,
    db: AsyncSession = Depends(get_db),
    _user=Depends(require_fleet_manager),
):
    # Check duplicate plate/VIN
    existing = await db.execute(
        select(Vehicle).where(
            (Vehicle.plate_number == data.plate_number) | (Vehicle.vin == data.vin)
        )
    )
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Vehicle with this plate number or VIN already exists")

    vehicle = Vehicle(**data.model_dump())
    db.add(vehicle)
    await db.flush()
    await db.refresh(vehicle)
    return vehicle


@router.get("/", response_model=VehicleListResponse)
async def list_vehicles(
    skip: int = 0,
    limit: int = 50,
    status: str = Query(None, description="Filter by status"),
    search: str = Query(None, description="Search plate number, make, or model"),
    db: AsyncSession = Depends(get_db),
    _user=Depends(require_supervisor),
):
    query = select(Vehicle)

    if status:
        query = query.where(Vehicle.status == status)
    if search:
        search_term = f"%{search}%"
        query = query.where(
            (Vehicle.plate_number.ilike(search_term)) |
            (Vehicle.make.ilike(search_term)) |
            (Vehicle.model.ilike(search_term))
        )

    # Count
    count_query = select(func.count()).select_from(query.subquery())
    count_result = await db.execute(count_query)
    total = count_result.scalar()

    # Paginate
    result = await db.execute(query.offset(skip).limit(limit).order_by(Vehicle.created_at.desc()))
    vehicles = result.scalars().all()

    return VehicleListResponse(vehicles=vehicles, total=total)


@router.get("/stats", response_model=VehicleStats)
async def vehicle_stats(
    db: AsyncSession = Depends(get_db),
    _user=Depends(require_supervisor),
):
    result = await db.execute(select(Vehicle))
    vehicles = result.scalars().all()

    status_counts = {"available": 0, "assigned": 0, "in_service": 0, "charging": 0, "maintenance": 0, "out_of_service": 0}
    soc_values = []

    for v in vehicles:
        if v.status in status_counts:
            status_counts[v.status] += 1
        if v.current_soc is not None:
            soc_values.append(v.current_soc)

    return VehicleStats(
        total_vehicles=len(vehicles),
        available=status_counts["available"],
        assigned=status_counts["assigned"],
        in_service=status_counts["in_service"],
        charging=status_counts["charging"],
        maintenance=status_counts["maintenance"],
        out_of_service=status_counts["out_of_service"],
        average_soc=round(sum(soc_values) / len(soc_values), 1) if soc_values else None,
    )


@router.get("/{vehicle_id}", response_model=VehicleResponse)
async def get_vehicle(
    vehicle_id: int,
    db: AsyncSession = Depends(get_db),
    _user=Depends(require_supervisor),
):
    result = await db.execute(select(Vehicle).where(Vehicle.id == vehicle_id))
    vehicle = result.scalar_one_or_none()
    if not vehicle:
        raise HTTPException(status_code=404, detail="Vehicle not found")
    return vehicle


@router.put("/{vehicle_id}", response_model=VehicleResponse)
async def update_vehicle(
    vehicle_id: int,
    data: VehicleUpdate,
    db: AsyncSession = Depends(get_db),
    _user=Depends(require_fleet_manager),
):
    result = await db.execute(select(Vehicle).where(Vehicle.id == vehicle_id))
    vehicle = result.scalar_one_or_none()
    if not vehicle:
        raise HTTPException(status_code=404, detail="Vehicle not found")

    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(vehicle, field, value)

    await db.flush()
    await db.refresh(vehicle)
    return vehicle


@router.delete("/{vehicle_id}", status_code=204)
async def delete_vehicle(
    vehicle_id: int,
    db: AsyncSession = Depends(get_db),
    _user=Depends(require_fleet_manager),
):
    result = await db.execute(select(Vehicle).where(Vehicle.id == vehicle_id))
    vehicle = result.scalar_one_or_none()
    if not vehicle:
        raise HTTPException(status_code=404, detail="Vehicle not found")

    await db.delete(vehicle)
