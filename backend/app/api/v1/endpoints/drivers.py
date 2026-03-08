"""Driver management endpoints — CRUD, onboarding, stats."""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from app.core.database import get_db
from app.core.security import require_supervisor, require_fleet_manager
from app.models.driver import Driver
from app.schemas.driver import (
    DriverCreate, DriverUpdate, DriverResponse,
    DriverListResponse, DriverStats,
)

router = APIRouter(prefix="/drivers", tags=["Drivers"])


@router.post("/", response_model=DriverResponse, status_code=201)
async def create_driver(
    data: DriverCreate,
    db: AsyncSession = Depends(get_db),
    _user=Depends(require_fleet_manager),
):
    existing = await db.execute(select(Driver).where(Driver.phone == data.phone))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Driver with this phone number already exists")

    driver = Driver(**data.model_dump())
    db.add(driver)
    await db.flush()
    await db.refresh(driver)
    return driver


@router.get("/", response_model=DriverListResponse)
async def list_drivers(
    skip: int = 0,
    limit: int = 50,
    status: str = Query(None, description="Filter by status"),
    search: str = Query(None, description="Search by name or phone"),
    db: AsyncSession = Depends(get_db),
    _user=Depends(require_supervisor),
):
    query = select(Driver)

    if status:
        query = query.where(Driver.status == status)
    if search:
        search_term = f"%{search}%"
        query = query.where(
            (Driver.first_name.ilike(search_term)) |
            (Driver.last_name.ilike(search_term)) |
            (Driver.phone.ilike(search_term))
        )

    count_query = select(func.count()).select_from(query.subquery())
    count_result = await db.execute(count_query)
    total = count_result.scalar()

    result = await db.execute(query.offset(skip).limit(limit).order_by(Driver.created_at.desc()))
    drivers = result.scalars().all()

    return DriverListResponse(drivers=drivers, total=total)


@router.get("/stats", response_model=DriverStats)
async def driver_stats(
    db: AsyncSession = Depends(get_db),
    _user=Depends(require_supervisor),
):
    result = await db.execute(select(Driver))
    drivers = result.scalars().all()

    counts = {"active": 0, "pending": 0, "suspended": 0, "inactive": 0}
    for d in drivers:
        if d.status in counts:
            counts[d.status] += 1

    return DriverStats(
        total_drivers=len(drivers),
        active=counts["active"],
        pending=counts["pending"],
        suspended=counts["suspended"],
        inactive=counts["inactive"],
    )


@router.get("/{driver_id}", response_model=DriverResponse)
async def get_driver(
    driver_id: int,
    db: AsyncSession = Depends(get_db),
    _user=Depends(require_supervisor),
):
    result = await db.execute(select(Driver).where(Driver.id == driver_id))
    driver = result.scalar_one_or_none()
    if not driver:
        raise HTTPException(status_code=404, detail="Driver not found")
    return driver


@router.put("/{driver_id}", response_model=DriverResponse)
async def update_driver(
    driver_id: int,
    data: DriverUpdate,
    db: AsyncSession = Depends(get_db),
    _user=Depends(require_fleet_manager),
):
    result = await db.execute(select(Driver).where(Driver.id == driver_id))
    driver = result.scalar_one_or_none()
    if not driver:
        raise HTTPException(status_code=404, detail="Driver not found")

    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(driver, field, value)

    await db.flush()
    await db.refresh(driver)
    return driver


@router.put("/{driver_id}/activate", response_model=DriverResponse)
async def activate_driver(
    driver_id: int,
    db: AsyncSession = Depends(get_db),
    _user=Depends(require_fleet_manager),
):
    """
    Activate a driver (admin approval).
    Driver must be in 'pending' status. Once activated, they become
    eligible for vehicle assignment.
    """
    result = await db.execute(select(Driver).where(Driver.id == driver_id))
    driver = result.scalar_one_or_none()
    if not driver:
        raise HTTPException(status_code=404, detail="Driver not found")

    if driver.status not in ("pending", "suspended"):
        raise HTTPException(
            status_code=400,
            detail=f"Cannot activate driver with status '{driver.status}'. Must be 'pending' or 'suspended'.",
        )

    driver.status = "active"
    await db.flush()
    await db.refresh(driver)
    return driver


@router.put("/{driver_id}/suspend", response_model=DriverResponse)
async def suspend_driver(
    driver_id: int,
    db: AsyncSession = Depends(get_db),
    _user=Depends(require_fleet_manager),
):
    result = await db.execute(select(Driver).where(Driver.id == driver_id))
    driver = result.scalar_one_or_none()
    if not driver:
        raise HTTPException(status_code=404, detail="Driver not found")

    driver.status = "suspended"
    await db.flush()
    await db.refresh(driver)
    return driver
