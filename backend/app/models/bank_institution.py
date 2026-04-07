"""Bank Institution model — partner banking institutions."""

from sqlalchemy import (
    Column, Integer, String, Boolean, DateTime, Text, Numeric, 
    func, Date
)
from sqlalchemy.orm import relationship
from app.core.database import Base


class BankInstitution(Base):
    __tablename__ = "bank_institutions"

    id = Column(Integer, primary_key=True, index=True)
    
    # Bank details
    bank_name = Column(String(100), nullable=False, unique=True, index=True)
    bank_code = Column(String(10), nullable=True)
    bank_short_name = Column(String(20), nullable=True)
    
    # Contact information
    contact_email = Column(String(255), nullable=True)
    contact_phone = Column(String(20), nullable=True)
    contact_person_name = Column(String(200), nullable=True)
    
    # Partnership details
    partnership_status = Column(String(20), default="active")
    partnership_start_date = Column(Date, nullable=True)
    
    # Financial settings
    commission_rate = Column(Numeric(5, 2), nullable=True)
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())