"""Bank Management API — Admin only: manage partner banks and bank users."""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from app.core.database import get_db
from app.core.security import require_admin, hash_password
from app.models.bank_institution import BankInstitution
from app.models.bank_user import BankUser
from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import date, datetime

router = APIRouter(prefix="/admin/bank-management", tags=["Bank Management - Admin"])

# ============ Schemas ============

class BankInstitutionCreate(BaseModel):
    bank_name: str = Field(..., max_length=100)
    bank_code: Optional[str] = None
    bank_short_name: Optional[str] = None
    contact_email: Optional[str] = None
    contact_phone: Optional[str] = None
    contact_person_name: Optional[str] = None
    commission_rate: Optional[float] = None

class BankInstitutionResponse(BaseModel):
    id: int
    bank_name: str
    bank_code: Optional[str]
    bank_short_name: Optional[str]
    contact_email: Optional[str]
    contact_phone: Optional[str]
    contact_person_name: Optional[str]
    partnership_status: str
    commission_rate: Optional[float]
    created_at: datetime
    
    class Config:
        from_attributes = True

class BankUserCreate(BaseModel):
    bank_institution_id: int
    first_name: str = Field(..., max_length=100)
    last_name: str = Field(..., max_length=100)
    email: str
    phone: str
    password: str = Field(..., min_length=6)
    role: str = "bank_staff"

class BankUserResponse(BaseModel):
    id: int
    bank_institution_id: int
    bank_name: Optional[str]
    first_name: str
    last_name: str
    email: str
    phone: str
    role: str
    is_active: bool
    created_at: datetime
    
    class Config:
        from_attributes = True

# ============ Bank Institution Endpoints ============

@router.post("/institutions", response_model=BankInstitutionResponse, status_code=201)
async def create_bank_institution(
    data: BankInstitutionCreate,
    db: AsyncSession = Depends(get_db),
    _user=Depends(require_admin),
):
    """Admin creates a new partner bank."""
    existing = await db.execute(
        select(BankInstitution).where(BankInstitution.bank_name == data.bank_name)
    )
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Bank already exists")
    
    institution = BankInstitution(**data.model_dump())
    db.add(institution)
    await db.flush()
    await db.refresh(institution)
    return institution

@router.get("/institutions", response_model=List[BankInstitutionResponse])
async def list_bank_institutions(
    db: AsyncSession = Depends(get_db),
    _user=Depends(require_admin),
):
    """Admin lists all partner banks."""
    result = await db.execute(select(BankInstitution).order_by(BankInstitution.bank_name))
    institutions = result.scalars().all()
    return institutions

# ============ Bank User Endpoints ============

@router.post("/users", response_model=BankUserResponse, status_code=201)
async def create_bank_user(
    data: BankUserCreate,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_admin),
):
    """Admin creates a bank user (bank employee)."""
    # Check email uniqueness
    existing = await db.execute(select(BankUser).where(BankUser.email == data.email))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Email already registered")
    
    # Check phone uniqueness
    existing = await db.execute(select(BankUser).where(BankUser.phone == data.phone))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Phone already registered")
    
    # Check bank exists
    bank = await db.execute(
        select(BankInstitution).where(BankInstitution.id == data.bank_institution_id)
    )
    if not bank.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Bank not found")
    
    user = BankUser(
        **data.model_dump(exclude={'password'}),
        hashed_password=hash_password(data.password),
        created_by_admin_id=current_user.id
    )
    db.add(user)
    await db.flush()
    await db.refresh(user)
    
    return {
        **user.__dict__,
        'bank_name': (await db.execute(
            select(BankInstitution.bank_name).where(BankInstitution.id == user.bank_institution_id)
        )).scalar()
    }

@router.get("/users", response_model=List[BankUserResponse])
async def list_bank_users(
    bank_id: int = Query(None, description="Filter by bank"),
    db: AsyncSession = Depends(get_db),
    _user=Depends(require_admin),
):
    """Admin lists all bank users."""
    query = select(BankUser)
    if bank_id:
        query = query.where(BankUser.bank_institution_id == bank_id)
    
    result = await db.execute(query.order_by(BankUser.created_at.desc()))
    users = result.scalars().all()
    
    # Enrich with bank names
    user_responses = []
    for user in users:
        bank_result = await db.execute(
            select(BankInstitution.bank_name).where(BankInstitution.id == user.bank_institution_id)
        )
        user_responses.append({
            **user.__dict__,
            'bank_name': bank_result.scalar()
        })
    
    return user_responses

@router.put("/users/{user_id}/toggle-status")
async def toggle_bank_user_status(
    user_id: int,
    db: AsyncSession = Depends(get_db),
    _user=Depends(require_admin),
):
    """Admin activates/deactivates a bank user."""
    result = await db.execute(select(BankUser).where(BankUser.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="Bank user not found")
    
    user.is_active = not user.is_active
    await db.flush()
    
    return {"message": f"Bank user {'activated' if user.is_active else 'deactivated'}"}