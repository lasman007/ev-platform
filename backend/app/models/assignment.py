"""Vehicle-Driver Assignment model — tracks who is assigned to which vehicle."""

from sqlalchemy import (
    Column, Integer, String, DateTime, Date, Text,
    ForeignKey, Boolean, func, Index, CheckConstraint,
)
from app.core.database import Base


class VehicleAssignment(Base):
    __tablename__ = "vehicle_assignments"

    id = Column(Integer, primary_key=True, index=True)

    vehicle_id = Column(Integer, ForeignKey("vehicles.id"), nullable=False, index=True)
    driver_id = Column(Integer, ForeignKey("drivers.id"), nullable=False, index=True)

    # Assignment period
    start_date = Column(Date, nullable=False)
    expected_end_date = Column(Date, nullable=True, comment="Planned end of assignment")
    actual_end_date = Column(Date, nullable=True, comment="When assignment actually ended")

    # Status
    is_active = Column(Boolean, default=True, index=True)

    # Reason tracking
    assignment_notes = Column(Text, nullable=True, comment="Notes when assignment was created")
    end_reason = Column(
        String(50), nullable=True,
        comment="contract_ended | driver_suspended | driver_requested | admin_reassignment",
    )
    end_notes = Column(Text, nullable=True, comment="Notes when assignment was ended")

    # Who made the assignment
    assigned_by_user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    ended_by_user_id = Column(Integer, ForeignKey("users.id"), nullable=True)

    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        # Ensure only one active assignment per vehicle
        Index(
            "idx_unique_active_vehicle",
            "vehicle_id",
            unique=True,
            postgresql_where=Column("is_active") == True,
        ),
        # Ensure only one active assignment per driver
        Index(
            "idx_unique_active_driver",
            "driver_id",
            unique=True,
            postgresql_where=Column("is_active") == True,
        ),
    )
