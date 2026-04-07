"""Bank User model — employees of partner banks who onboard customers."""

from sqlalchemy import (
    Column, Integer, String, Boolean, DateTime, ForeignKey, 
    func, Text
)
from app.core.database import Base


class BankUser(Base):
    __tablename__ = "bank_users"

    id = Column(Integer, primary_key=True, index=True)
    
    # Foreign key to bank institution
    bank_institution_id = Column(Integer, ForeignKey("bank_institutions.id"), nullable=False, index=True)
    
    # User details
    first_name = Column(String(100), nullable=False)
    last_name = Column(String(100), nullable=False)
    email = Column(String(255), nullable=False, unique=True, index=True)
    phone = Column(String(20), nullable=False, unique=True)
    
    # Authentication
    hashed_password = Column(String(255), nullable=False)
    
    # Role and status
    role = Column(String(50), default="bank_staff")
    is_active = Column(Boolean, default=True)
    
    # Who created this user (admin)
    created_by_admin_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    last_login = Column(DateTime(timezone=True), nullable=True)