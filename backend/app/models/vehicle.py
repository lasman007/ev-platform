"""Vehicle model — EV fleet registration and tracking."""

from sqlalchemy import (
    Column, Integer, String, Float, Boolean, DateTime, Date,
    Enum, Text, ForeignKey, func,
)
from app.core.database import Base
import enum


class VehicleStatus(str, enum.Enum):
    AVAILABLE = "available"
    ASSIGNED = "assigned"          # Has driver, not on active trip
    IN_SERVICE = "in_service"      # On active trip
    CHARGING = "charging"
    MAINTENANCE = "maintenance"
    OUT_OF_SERVICE = "out_of_service"
    RETIRED = "retired"


class Vehicle(Base):
    __tablename__ = "vehicles"

    id = Column(Integer, primary_key=True, index=True)

    # Identity
    plate_number = Column(String(20), unique=True, index=True, nullable=False)
    vin = Column(String(50), unique=True, nullable=False, comment="Vehicle Identification Number")
    chassis_number = Column(String(50), nullable=True)

    # Specs
    make = Column(String(100), nullable=False)
    model = Column(String(100), nullable=False)
    year = Column(Integer, nullable=False)
    color = Column(String(50), nullable=True)
    seating_capacity = Column(Integer, default=4)

    # EV-specific
    battery_capacity_kwh = Column(Float, nullable=True, comment="Battery capacity in kWh")
    range_km = Column(Float, nullable=True, comment="Manufacturer rated range in km")
    motor_type = Column(String(100), nullable=True)
    charger_type = Column(String(50), nullable=True, comment="CCS, CHAdeMO, Type 2, etc.")

    # Operational
    status = Column(
        String(20),
        default=VehicleStatus.AVAILABLE.value,
        index=True,
    )
    current_soc = Column(Float, nullable=True, comment="Current State of Charge %")
    current_mileage_km = Column(Float, default=0)
    assigned_driver_id = Column(Integer, ForeignKey("drivers.id"), nullable=True)

    # Registration & compliance
    registration_date = Column(Date, nullable=True)
    insurance_expiry = Column(Date, nullable=True)
    inspection_expiry = Column(Date, nullable=True)
    permit_number = Column(String(100), nullable=True)

    # Notes
    notes = Column(Text, nullable=True)

    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
