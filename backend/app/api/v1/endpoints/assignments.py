"""Vehicle-Driver Assignment endpoints — assign, unassign, history."""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_
from datetime import date

from app.core.database import get_db
from app.core.security import get_current_user, require_fleet_manager, require_supervisor
from app.models.vehicle_assignment import VehicleAssignment
from app.models.vehicle import Vehicle
from app.models.driver import Driver
from app.models.user import User
from app.schemas.assignment import (
    AssignmentCreate, AssignmentEnd, AssignmentResponse,
    AssignmentListResponse, VALID_END_REASONS,
)

router = APIRouter(prefix="/assignments", tags=["Assignments"])


async def _enrich_assignment(assignment: VehicleAssignment, db: AsyncSession) -> AssignmentResponse:
    """Add vehicle and driver details to an assignment response."""
    response = AssignmentResponse.model_validate(assignment)

    # Fetch vehicle info
    v_result = await db.execute(select(Vehicle).where(Vehicle.id == assignment.vehicle_id))
    vehicle = v_result.scalar_one_or_none()
    if vehicle:
        response.vehicle_plate = vehicle.plate_number
        response.vehicle_make_model = f"{vehicle.make} {vehicle.model}"

    # Fetch driver info
    d_result = await db.execute(select(Driver).where(Driver.id == assignment.driver_id))
    driver = d_result.scalar_one_or_none()
    if driver:
        response.driver_name = f"{driver.first_name} {driver.last_name}"
        response.driver_phone = driver.phone

    return response


@router.post("/", response_model=AssignmentResponse, status_code=201)
async def create_assignment(
    data: AssignmentCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_fleet_manager),
):
    """
    Assign a driver to a vehicle.
    
    Rules enforced:
    - Vehicle must exist and be 'available'
    - Driver must exist and be 'active'
    - Neither can already have an active assignment
    """
    # Validate vehicle
    v_result = await db.execute(select(Vehicle).where(Vehicle.id == data.vehicle_id))
    vehicle = v_result.scalar_one_or_none()
    if not vehicle:
        raise HTTPException(status_code=404, detail="Vehicle not found")
    if vehicle.status != "available":
        raise HTTPException(
            status_code=400,
            detail=f"Vehicle is currently '{vehicle.status}' — only 'available' vehicles can be assigned",
        )

    # Validate driver
    d_result = await db.execute(select(Driver).where(Driver.id == data.driver_id))
    driver = d_result.scalar_one_or_none()
    if not driver:
        raise HTTPException(status_code=404, detail="Driver not found")
    if driver.status != "active":
        raise HTTPException(
            status_code=400,
            detail=f"Driver status is '{driver.status}' — only 'active' drivers can be assigned",
        )

    # Check no existing active assignment for this vehicle
    existing_vehicle = await db.execute(
        select(VehicleAssignment).where(
            and_(VehicleAssignment.vehicle_id == data.vehicle_id, VehicleAssignment.is_active == True)
        )
    )
    if existing_vehicle.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="This vehicle already has an active assignment")

    # Check no existing active assignment for this driver
    existing_driver = await db.execute(
        select(VehicleAssignment).where(
            and_(VehicleAssignment.driver_id == data.driver_id, VehicleAssignment.is_active == True)
        )
    )
    if existing_driver.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="This driver already has an active assignment")

    # Create assignment
    assignment = VehicleAssignment(
        vehicle_id=data.vehicle_id,
        driver_id=data.driver_id,
        start_date=data.start_date,
        expected_end_date=data.expected_end_date,
        assignment_notes=data.assignment_notes,
        assigned_by_user_id=current_user.id,
        is_active=True,
    )
    db.add(assignment)

    # Update vehicle status and link
    vehicle.status = "assigned"
    vehicle.assigned_driver_id = driver.id

    await db.flush()
    await db.refresh(assignment)

    return await _enrich_assignment(assignment, db)


@router.put("/{assignment_id}/end", response_model=AssignmentResponse)
async def end_assignment(
    assignment_id: int,
    data: AssignmentEnd,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_fleet_manager),
):
    """
    End an active vehicle-driver assignment.
    
    Valid reasons: contract_ended, driver_suspended, driver_requested, admin_reassignment
    """
    if data.end_reason not in VALID_END_REASONS:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid end_reason. Must be one of: {', '.join(VALID_END_REASONS)}",
        )

    # Find the assignment
    result = await db.execute(
        select(VehicleAssignment).where(VehicleAssignment.id == assignment_id)
    )
    assignment = result.scalar_one_or_none()
    if not assignment:
        raise HTTPException(status_code=404, detail="Assignment not found")
    if not assignment.is_active:
        raise HTTPException(status_code=400, detail="This assignment is already ended")

    # End the assignment
    assignment.is_active = False
    assignment.actual_end_date = date.today()
    assignment.end_reason = data.end_reason
    assignment.end_notes = data.end_notes
    assignment.ended_by_user_id = current_user.id

    # Release the vehicle back to available
    v_result = await db.execute(select(Vehicle).where(Vehicle.id == assignment.vehicle_id))
    vehicle = v_result.scalar_one_or_none()
    if vehicle:
        vehicle.status = "available"
        vehicle.assigned_driver_id = None

    # If driver was suspended, update their status too
    if data.end_reason == "driver_suspended":
        d_result = await db.execute(select(Driver).where(Driver.id == assignment.driver_id))
        driver = d_result.scalar_one_or_none()
        if driver:
            driver.status = "suspended"

    await db.flush()
    await db.refresh(assignment)

    return await _enrich_assignment(assignment, db)


@router.get("/", response_model=AssignmentListResponse)
async def list_assignments(
    active_only: bool = Query(False, description="Show only active assignments"),
    skip: int = 0,
    limit: int = 50,
    db: AsyncSession = Depends(get_db),
    _user=Depends(require_supervisor),
):
    """List all assignments, optionally filtered to active only."""
    query = select(VehicleAssignment)
    if active_only:
        query = query.where(VehicleAssignment.is_active == True)

    # Count
    count_query = select(func.count()).select_from(query.subquery())
    count_result = await db.execute(count_query)
    total = count_result.scalar()

    # Fetch
    result = await db.execute(
        query.order_by(VehicleAssignment.created_at.desc()).offset(skip).limit(limit)
    )
    assignments = result.scalars().all()

    enriched = [await _enrich_assignment(a, db) for a in assignments]
    return AssignmentListResponse(assignments=enriched, total=total)


@router.get("/active", response_model=list[AssignmentResponse])
async def list_active_assignments(
    db: AsyncSession = Depends(get_db),
    _user=Depends(require_supervisor),
):
    """Get all currently active assignments."""
    result = await db.execute(
        select(VehicleAssignment)
        .where(VehicleAssignment.is_active == True)
        .order_by(VehicleAssignment.start_date.desc())
    )
    assignments = result.scalars().all()
    return [await _enrich_assignment(a, db) for a in assignments]


@router.get("/vehicle/{vehicle_id}", response_model=list[AssignmentResponse])
async def vehicle_assignment_history(
    vehicle_id: int,
    db: AsyncSession = Depends(get_db),
    _user=Depends(require_supervisor),
):
    """Get assignment history for a specific vehicle."""
    result = await db.execute(
        select(VehicleAssignment)
        .where(VehicleAssignment.vehicle_id == vehicle_id)
        .order_by(VehicleAssignment.start_date.desc())
    )
    assignments = result.scalars().all()
    return [await _enrich_assignment(a, db) for a in assignments]


@router.get("/driver/{driver_id}", response_model=list[AssignmentResponse])
async def driver_assignment_history(
    driver_id: int,
    db: AsyncSession = Depends(get_db),
    _user=Depends(require_supervisor),
):
    """Get assignment history for a specific driver."""
    result = await db.execute(
        select(VehicleAssignment)
        .where(VehicleAssignment.driver_id == driver_id)
        .order_by(VehicleAssignment.start_date.desc())
    )
    assignments = result.scalars().all()
    return [await _enrich_assignment(a, db) for a in assignments]
