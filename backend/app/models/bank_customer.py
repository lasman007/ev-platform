"""Bank Customer model — individual customers onboarded by bank users."""

from sqlalchemy import (
    Column, Integer, String, Boolean, DateTime, Date, Text,
    ForeignKey, func
)
from app.core.database import Base


class BankCustomer(Base):
    __tablename__ = "bank_customers"

    id = Column(Integer, primary_key=True, index=True)
    
    # Foreign keys
    bank_institution_id = Column(Integer, ForeignKey("bank_institutions.id"), nullable=False, index=True)
    onboarded_by_bank_user_id = Column(Integer, ForeignKey("bank_users.id"), nullable=False, index=True)
    verified_by_bank_user_id = Column(Integer, ForeignKey("bank_users.id"), nullable=True)
    
    # Personal info
    first_name = Column(String(100), nullable=False)
    last_name = Column(String(100), nullable=False)
    phone = Column(String(20), unique=True, index=True, nullable=False)
    email = Column(String(255), nullable=True)
    date_of_birth = Column(Date, nullable=True)
    address = Column(Text, nullable=True)
    
    # Identity & verification
    nin = Column(String(20), nullable=True)
    bvn = Column(String(20), nullable=True)
    nin_verified = Column(Boolean, default=False)
    verification_status = Column(String(20), default="pending")  # pending, verified, rejected
    verification_notes = Column(Text, nullable=True)
    
    # Application details
    product_type = Column(String(50), nullable=True)  # EV_loan, vehicle_rental, lease
    
    # Emergency contact
    emergency_contact_name = Column(String(200), nullable=True)
    emergency_contact_phone = Column(String(20), nullable=True)
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    verified_at = Column(DateTime(timezone=True), nullable=True)