"""Bank Institution API — Manage partner banking institutions."""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from app.core.database import get_db
from app.core.security import require_admin, require_supervisor
from app.models.bank_institution import BankInstitution
from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import date

router = APIRouter(prefix="/admin/bank-institutions", tags=["Bank Institutions"])

# Schemas
class BankInstitutionCreate(BaseModel):
    bank_name: str = Field(..., max_length=100)
    bank_code: Optional[str] = Field(None, max_length=10)
    bank_short_name: Optional[str] = Field(None, max_length=20)
    contact_email: Optional[str] = None
    contact_phone: Optional[str] = None
    contact_person_name: Optional[str] = None
    business_address: Optional[str] = None
    partnership_status: str = "active"
    partnership_start_date: Optional[date] = None
    commission_rate: Optional[float] = None
    notes: Optional[str] = None

class BankInstitutionUpdate(BaseModel):
    bank_name: Optional[str] = None
    bank_code: Optional[str] = None
    bank_short_name: Optional[str] = None
    contact_email: Optional[str] = None
    contact_phone: Optional[str] = None
    contact_person_name: Optional[str] = None
    business_address: Optional[str] = None
    partnership_status: Optional[str] = None
    partnership_start_date: Optional[date] = None
    commission_rate: Optional[float] = None
    notes: Optional[str] = None

class BankInstitutionResponse(BaseModel):
    id: int
    bank_name: str
    bank_code: Optional[str]
    bank_short_name: Optional[str]
    contact_email: Optional[str]
    contact_phone: Optional[str]
    contact_person_name: Optional[str]
    business_address: Optional[str]
    partnership_status: str
    partnership_start_date: Optional[date]
    commission_rate: Optional[float]
    notes: Optional[str]
    created_at: date
    updated_at: date
    
    class Config:
        from_attributes = True

class BankInstitutionListResponse(BaseModel):
    institutions: List[BankInstitutionResponse]
    total: int

# Endpoints
@router.post("/", response_model=BankInstitutionResponse, status_code=201)
async def create_bank_institution(
    data: BankInstitutionCreate,
    db: AsyncSession = Depends(get_db),
    _user=Depends(require_admin),
):
    """Create a new bank institution (admin only)."""
    # Check if bank name exists
    existing = await db.execute(
        select(BankInstitution).where(BankInstitution.bank_name == data.bank_name)
    )
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Bank institution already exists")
    
    institution = BankInstitution(**data.model_dump())
    db.add(institution)
    await db.flush()
    await db.refresh(institution)
    return institution

@router.get("/", response_model=BankInstitutionListResponse)
async def list_bank_institutions(
    skip: int = 0,
    limit: int = 50,
    status: str = Query(None, description="Filter by partnership status"),
    search: str = Query(None, description="Search by bank name or code"),
    db: AsyncSession = Depends(get_db),
    _user=Depends(require_supervisor),
):
    """List all bank institutions."""
    query = select(BankInstitution)
    
    if status:
        query = query.where(BankInstitution.partnership_status == status)
    if search:
        search_term = f"%{search}%"
        query = query.where(
            (BankInstitution.bank_name.ilike(search_term)) |
            (BankInstitution.bank_code.ilike(search_term))
        )
    
    count_query = select(func.count()).select_from(query.subquery())
    count_result = await db.execute(count_query)
    total = count_result.scalar()
    
    result = await db.execute(
        query.offset(skip).limit(limit).order_by(BankInstitution.bank_name)
    )
    institutions = result.scalars().all()
    
    return BankInstitutionListResponse(institutions=institutions, total=total)

@router.get("/{institution_id}", response_model=BankInstitutionResponse)
async def get_bank_institution(
    institution_id: int,
    db: AsyncSession = Depends(get_db),
    _user=Depends(require_supervisor),
):
    """Get a specific bank institution."""
    result = await db.execute(
        select(BankInstitution).where(BankInstitution.id == institution_id)
    )
    institution = result.scalar_one_or_none()
    if not institution:
        raise HTTPException(status_code=404, detail="Bank institution not found")
    return institution

@router.put("/{institution_id}", response_model=BankInstitutionResponse)
async def update_bank_institution(
    institution_id: int,
    data: BankInstitutionUpdate,
    db: AsyncSession = Depends(get_db),
    _user=Depends(require_admin),
):
    """Update a bank institution."""
    result = await db.execute(
        select(BankInstitution).where(BankInstitution.id == institution_id)
    )
    institution = result.scalar_one_or_none()
    if not institution:
        raise HTTPException(status_code=404, detail="Bank institution not found")
    
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(institution, field, value)
    
    await db.flush()
    await db.refresh(institution)
    return institution