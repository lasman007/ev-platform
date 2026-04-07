"""Bank Customers API — View all customers onboarded by bank users."""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_
from app.core.database import get_db
from app.core.security import require_supervisor, require_admin
from app.models.bank_customer import BankCustomer
from app.models.bank_institution import BankInstitution
from app.models.bank_user import BankUser
from pydantic import BaseModel
from typing import Optional, List
from datetime import date, datetime

router = APIRouter(prefix="/admin/bank-customers", tags=["Bank Customers"])

# Schemas
class BankCustomerResponse(BaseModel):
    id: int
    bank_institution_id: int
    bank_name: Optional[str] = None
    onboarded_by_bank_user_id: int
    onboarded_by_name: Optional[str] = None
    verified_by_bank_user_id: Optional[int] = None
    first_name: str
    last_name: str
    phone: str
    email: Optional[str]
    date_of_birth: Optional[date]
    address: Optional[str]
    nin: Optional[str]
    bvn: Optional[str]
    nin_verified: bool
    bvn_verified: bool
    verification_status: str
    application_status: str
    product_type: Optional[str]
    emergency_contact_name: Optional[str]
    emergency_contact_phone: Optional[str]
    notes: Optional[str]
    created_at: datetime
    verified_at: Optional[datetime]
    
    class Config:
        from_attributes = True

class BankCustomerListResponse(BaseModel):
    customers: List[BankCustomerResponse]
    total: int

class BankCustomerStats(BaseModel):
    total_customers: int
    verified: int
    pending: int
    rejected: int
    by_bank: List[dict]

# Endpoints
@router.get("/", response_model=BankCustomerListResponse)
async def list_bank_customers(
    skip: int = 0,
    limit: int = 50,
    bank_id: int = Query(None, description="Filter by bank institution"),
    verification_status: str = Query(None, description="pending | verified | rejected"),
    application_status: str = Query(None, description="applied | under_review | approved | rejected"),
    search: str = Query(None, description="Search by name, phone, email, NIN, or BVN"),
    db: AsyncSession = Depends(get_db),
    _user=Depends(require_supervisor),
):
    """List all bank customers (admin/supervisor view)."""
    query = select(BankCustomer)
    
    if bank_id:
        query = query.where(BankCustomer.bank_institution_id == bank_id)
    if verification_status:
        query = query.where(BankCustomer.verification_status == verification_status)
    if application_status:
        query = query.where(BankCustomer.application_status == application_status)
    if search:
        search_term = f"%{search}%"
        query = query.where(
            (BankCustomer.first_name.ilike(search_term)) |
            (BankCustomer.last_name.ilike(search_term)) |
            (BankCustomer.phone.ilike(search_term)) |
            (BankCustomer.email.ilike(search_term)) |
            (BankCustomer.nin.ilike(search_term)) |
            (BankCustomer.bvn.ilike(search_term))
        )
    
    count_query = select(func.count()).select_from(query.subquery())
    count_result = await db.execute(count_query)
    total = count_result.scalar()
    
    result = await db.execute(
        query.offset(skip).limit(limit).order_by(BankCustomer.created_at.desc())
    )
    customers = result.scalars().all()
    
    # Enrich with bank names and onboarder names
    customer_responses = []
    for customer in customers:
        # Get bank name
        bank_result = await db.execute(
            select(BankInstitution.bank_name).where(BankInstitution.id == customer.bank_institution_id)
        )
        bank_name = bank_result.scalar()
        
        # Get onboarder name
        onboarder_result = await db.execute(
            select(BankUser).where(BankUser.id == customer.onboarded_by_bank_user_id)
        )
        onboarder = onboarder_result.scalar_one_or_none()
        onboarded_by_name = f"{onboarder.first_name} {onboarder.last_name}" if onboarder else None
        
        customer_responses.append({
            **customer.__dict__,
            'bank_name': bank_name,
            'onboarded_by_name': onboarded_by_name
        })
    
    return BankCustomerListResponse(customers=customer_responses, total=total)

@router.get("/stats", response_model=BankCustomerStats)
async def get_bank_customer_stats(
    db: AsyncSession = Depends(get_db),
    _user=Depends(require_supervisor),
):
    """Get statistics about bank customers."""
    # Total customers
    result = await db.execute(select(func.count()).select_from(BankCustomer))
    total = result.scalar()
    
    # By verification status
    result = await db.execute(
        select(BankCustomer.verification_status, func.count())
        .group_by(BankCustomer.verification_status)
    )
    status_counts = {row[0]: row[1] for row in result}
    
    # By bank
    result = await db.execute(
        select(
            BankInstitution.bank_name,
            func.count(BankCustomer.id)
        )
        .join(BankCustomer, BankInstitution.id == BankCustomer.bank_institution_id)
        .group_by(BankInstitution.bank_name)
        .order_by(func.count(BankCustomer.id).desc())
        .limit(10)
    )
    by_bank = [{"bank_name": row[0], "count": row[1]} for row in result]
    
    return BankCustomerStats(
        total_customers=total,
        verified=status_counts.get('verified', 0),
        pending=status_counts.get('pending', 0),
        rejected=status_counts.get('rejected', 0),
        by_bank=by_bank
    )

@router.get("/{customer_id}", response_model=BankCustomerResponse)
async def get_bank_customer(
    customer_id: int,
    db: AsyncSession = Depends(get_db),
    _user=Depends(require_supervisor),
):
    """Get a specific bank customer."""
    result = await db.execute(
        select(BankCustomer).where(BankCustomer.id == customer_id)
    )
    customer = result.scalar_one_or_none()
    if not customer:
        raise HTTPException(status_code=404, detail="Bank customer not found")
    
    # Get bank name
    bank_result = await db.execute(
        select(BankInstitution.bank_name).where(BankInstitution.id == customer.bank_institution_id)
    )
    bank_name = bank_result.scalar()
    
    # Get onboarder name
    onboarder_result = await db.execute(
        select(BankUser).where(BankUser.id == customer.onboarded_by_bank_user_id)
    )
    onboarder = onboarder_result.scalar_one_or_none()
    onboarded_by_name = f"{onboarder.first_name} {onboarder.last_name}" if onboarder else None
    
    return {
        **customer.__dict__,
        'bank_name': bank_name,
        'onboarded_by_name': onboarded_by_name
    }