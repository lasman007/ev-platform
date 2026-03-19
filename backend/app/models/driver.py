"""Driver model — onboarding, profiles, and contract tracking."""

from sqlalchemy import (
    Column, Integer, String, Float, Boolean, DateTime, Date,
    Text, ForeignKey, func,
)
from app.core.database import Base
import enum


class DriverStatus(str, enum.Enum):
    PENDING = "pending"          # Onboarding in progress
    ACTIVE = "active"            # Cleared and driving
    SUSPENDED = "suspended"      # Temporarily suspended
    INACTIVE = "inactive"        # Voluntarily inactive
    TERMINATED = "terminated"    # Contract ended


class Driver(Base):
    __tablename__ = "drivers"

    id = Column(Integer, primary_key=True, index=True)

    # Personal info
    first_name = Column(String(100), nullable=False)
    last_name = Column(String(100), nullable=False)
    phone = Column(String(20), unique=True, index=True, nullable=False)
    email = Column(String(255), nullable=True)
    date_of_birth = Column(Date, nullable=True)
    address = Column(Text, nullable=True)
    profile_photo_url = Column(String(500), nullable=True)

    # Identity & verification
    nin = Column(String(20), nullable=True, comment="National Identification Number")
    bvn = Column(String(20), nullable=True, comment="Bank Verification Number")
    drivers_license_number = Column(String(50), nullable=True)
    drivers_license_expiry = Column(Date, nullable=True)
    nin_verified = Column(Boolean, default=False)
    license_verified = Column(Boolean, default=False)

    # Contract
    contract_start_date = Column(Date, nullable=True)
    contract_end_date = Column(Date, nullable=True)
    contract_type = Column(String(50), nullable=True, comment="full_time | part_time | lease")
    monthly_rental_amount = Column(Float, nullable=True, comment="Monthly vehicle rental in Naira")

    # Operational
    status = Column(String(20), default=DriverStatus.PENDING.value, index=True)
    credit_score = Column(Integer, default=100, comment="Internal credit score 0-200")
    total_trips = Column(Integer, default=0)
    total_distance_km = Column(Float, default=0)
    average_rating = Column(Float, default=0)

    # Emergency contact
    emergency_contact_name = Column(String(200), nullable=True)
    emergency_contact_phone = Column(String(20), nullable=True)

    # Mobile app link — connects a Driver record to a mobile User account
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True, unique=True,
                     comment="Linked User account for mobile driver login")

    # Notes
    notes = Column(Text, nullable=True)

    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
