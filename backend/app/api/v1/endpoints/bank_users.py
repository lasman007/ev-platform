"""Bank Users API — Manage bank employees who onboard customers."""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from app.core.database import get_db
from app.core.security import require_admin, hash_password, get_current_user
from app.models.bank_user import BankUser
from app.models.bank_institution import BankInstitution
from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime

router = APIRouter(prefix="/admin/bank-users", tags=["Bank Users"])

# Schemas
class BankUserCreate(BaseModel):
    bank_institution_id: int
    first_name: str = Field(..., max_length=100)
    last_name: str = Field(..., max_length=100)
    email: str
    phone: str
    password: str = Field(..., min_length=6)
    role: str = "bank_staff"
    notes: Optional[str] = None

class BankUserUpdate(BaseModel):
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    is_active: Optional[bool] = None
    role: Optional[str] = None
    notes: Optional[str] = None

class BankUserResponse(BaseModel):
    id: int
    bank_institution_id: int
    bank_name: Optional[str] = None
    first_name: str
    last_name: str
    email: str
    phone: str
    role: str
    is_active: bool
    notes: Optional[str]
    created_at: datetime
    last_login: Optional[datetime]
    
    class Config:
        from_attributes = True

class BankUserListResponse(BaseModel):
    users: List[BankUserResponse]
    total: int

# Endpoints
@router.post("/", response_model=BankUserResponse, status_code=201)
async def create_bank_user(
    data: BankUserCreate,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_admin),
):
    """Create a new bank user (admin only)."""
    # Check if email exists
    existing = await db.execute(select(BankUser).where(BankUser.email == data.email))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Email already registered")
    
    # Check if phone exists
    existing = await db.execute(select(BankUser).where(BankUser.phone == data.phone))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Phone number already registered")
    
    # Check if bank institution exists
    bank = await db.execute(
        select(BankInstitution).where(BankInstitution.id == data.bank_institution_id)
    )
    if not bank.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Bank institution not found")
    
    user = BankUser(
        **data.model_dump(exclude={'password'}),
        hashed_password=hash_password(data.password),
        created_by_admin_id=current_user.id
    )
    db.add(user)
    await db.flush()
    await db.refresh(user)
    
    # Get bank name for response
    result = await db.execute(
        select(BankInstitution.bank_name).where(BankInstitution.id == user.bank_institution_id)
    )
    bank_name = result.scalar()
    
    return {
        **user.__dict__,
        'bank_name': bank_name
    }

@router.get("/", response_model=BankUserListResponse)
async def list_bank_users(
    skip: int = 0,
    limit: int = 50,
    bank_id: int = Query(None, description="Filter by bank institution"),
    is_active: bool = Query(None, description="Filter by active status"),
    search: str = Query(None, description="Search by name or email"),
    db: AsyncSession = Depends(get_db),
    _user=Depends(require_admin),
):
    """List all bank users (admin only)."""
    query = select(BankUser)
    
    if bank_id:
        query = query.where(BankUser.bank_institution_id == bank_id)
    if is_active is not None:
        query = query.where(BankUser.is_active == is_active)
    if search:
        search_term = f"%{search}%"
        query = query.where(
            (BankUser.first_name.ilike(search_term)) |
            (BankUser.last_name.ilike(search_term)) |
            (BankUser.email.ilike(search_term))
        )
    
    count_query = select(func.count()).select_from(query.subquery())
    count_result = await db.execute(count_query)
    total = count_result.scalar()
    
    result = await db.execute(
        query.offset(skip).limit(limit).order_by(BankUser.created_at.desc())
    )
    users = result.scalars().all()
    
    # Get bank names for each user
    user_responses = []
    for user in users:
        bank_result = await db.execute(
            select(BankInstitution.bank_name).where(BankInstitution.id == user.bank_institution_id)
        )
        bank_name = bank_result.scalar()
        user_responses.append({
            **user.__dict__,
            'bank_name': bank_name
        })
    
    return BankUserListResponse(users=user_responses, total=total)

@router.put("/{user_id}/toggle-status", response_model=BankUserResponse)
async def toggle_bank_user_status(
    user_id: int,
    db: AsyncSession = Depends(get_db),
    _user=Depends(require_admin),
):
    """Activate or deactivate a bank user."""
    result = await db.execute(select(BankUser).where(BankUser.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="Bank user not found")
    
    user.is_active = not user.is_active
    await db.flush()
    await db.refresh(user)
    
    # Get bank name
    bank_result = await db.execute(
        select(BankInstitution.bank_name).where(BankInstitution.id == user.bank_institution_id)
    )
    bank_name = bank_result.scalar()
    
    return {**user.__dict__, 'bank_name': bank_name}