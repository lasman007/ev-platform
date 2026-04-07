"""Banks API — Admin view for verified bank customers."""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from app.core.database import get_db
from app.core.security import require_supervisor
from app.models.bank_customer import BankCustomer
from app.models.bank_institution import BankInstitution
from app.models.bank_user import BankUser
from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime

router = APIRouter(prefix="/banks", tags=["Banks - Admin View"])

# Schema for admin view - only verified customers
class VerifiedCustomerResponse(BaseModel):
    id: int
    first_name: str
    last_name: str
    phone: str
    email: Optional[str]
    bank_name: str
    onboarded_by: str
    verified_by: Optional[str]
    verification_date: Optional[datetime]
    created_at: datetime
    
    class Config:
        from_attributes = True

class VerifiedCustomerListResponse(BaseModel):
    customers: List[VerifiedCustomerResponse]
    total: int

@router.get("/", response_model=VerifiedCustomerListResponse)
async def get_verified_customers(
    skip: int = 0,
    limit: int = 50,
    bank_id: int = Query(None, description="Filter by bank"),
    search: str = Query(None, description="Search by name or phone"),
    db: AsyncSession = Depends(get_db),
    _user=Depends(require_supervisor),
):
    """
    ADMIN VIEW - Shows ONLY customers that have been verified by bank users.
    These are customers that passed due diligence at the bank level.
    """
    query = select(BankCustomer).where(
        BankCustomer.verification_status == "verified"
    )
    
    if bank_id:
        query = query.where(BankCustomer.bank_institution_id == bank_id)
    
    if search:
        search_term = f"%{search}%"
        query = query.where(
            (BankCustomer.first_name.ilike(search_term)) |
            (BankCustomer.last_name.ilike(search_term)) |
            (BankCustomer.phone.ilike(search_term))
        )
    
    # Get total count
    count_query = select(func.count()).select_from(query.subquery())
    count_result = await db.execute(count_query)
    total = count_result.scalar()
    
    # Get paginated results
    result = await db.execute(
        query.offset(skip).limit(limit).order_by(BankCustomer.verified_at.desc())
    )
    customers = result.scalars().all()
    
    # Enrich with bank and user names
    verified_customers = []
    for customer in customers:
        # Get bank name
        bank_result = await db.execute(
            select(BankInstitution.bank_name).where(BankInstitution.id == customer.bank_institution_id)
        )
        bank_name = bank_result.scalar() or "Unknown Bank"
        
        # Get onboarded by name
        onboarder_result = await db.execute(
            select(BankUser).where(BankUser.id == customer.onboarded_by_bank_user_id)
        )
        onboarder = onboarder_result.scalar_one_or_none()
        onboarded_by = f"{onboarder.first_name} {onboarder.last_name}" if onboarder else "Unknown"
        
        # Get verified by name
        verified_by = None
        if customer.verified_by_bank_user_id:
            verifier_result = await db.execute(
                select(BankUser).where(BankUser.id == customer.verified_by_bank_user_id)
            )
            verifier = verifier_result.scalar_one_or_none()
            verified_by = f"{verifier.first_name} {verifier.last_name}" if verifier else None
        
        verified_customers.append(VerifiedCustomerResponse(
            id=customer.id,
            first_name=customer.first_name,
            last_name=customer.last_name,
            phone=customer.phone,
            email=customer.email,
            bank_name=bank_name,
            onboarded_by=onboarded_by,
            verified_by=verified_by,
            verification_date=customer.verified_at,
            created_at=customer.created_at,
        ))
    
    return VerifiedCustomerListResponse(customers=verified_customers, total=total)

@router.get("/stats")
async def get_verification_stats(
    db: AsyncSession = Depends(get_db),
    _user=Depends(require_supervisor),
):
    """Get statistics about verified vs pending customers."""
    # Total verified
    verified_result = await db.execute(
        select(func.count()).select_from(BankCustomer).where(
            BankCustomer.verification_status == "verified"
        )
    )
    verified_count = verified_result.scalar()
    
    # Total pending
    pending_result = await db.execute(
        select(func.count()).select_from(BankCustomer).where(
            BankCustomer.verification_status == "pending"
        )
    )
    pending_count = pending_result.scalar()
    
    # By bank
    bank_stats = await db.execute(
        select(
            BankInstitution.bank_name,
            func.count(BankCustomer.id).filter(BankCustomer.verification_status == "verified"),
            func.count(BankCustomer.id).filter(BankCustomer.verification_status == "pending")
        )
        .join(BankCustomer, BankInstitution.id == BankCustomer.bank_institution_id)
        .group_by(BankInstitution.bank_name)
    )
    
    banks = [
        {
            "bank_name": row[0],
            "verified": row[1],
            "pending": row[2]
        }
        for row in bank_stats
    ]
    
    return {
        "total_verified": verified_count,
        "total_pending": pending_count,
        "by_bank": banks
    }