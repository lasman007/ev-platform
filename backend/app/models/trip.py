"""Trip model — full lifecycle from request to completion."""

from sqlalchemy import (
    Column, Integer, String, Float, Boolean, DateTime, Date,
    Text, ForeignKey, func, Index,
)
from app.core.database import Base


class FareConfig(Base):
    """Configurable fare pricing — one active config at a time."""
    __tablename__ = "fare_configs"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False, comment="e.g. 'Standard Lagos Rate'")
    base_fare = Column(Float, nullable=False, default=500.0, comment="Base fare in Naira")
    per_km_rate = Column(Float, nullable=False, default=150.0, comment="Rate per km in Naira")
    cancellation_fee = Column(Float, nullable=False, default=300.0, comment="Fee for post-dispatch cancel")
    min_fare = Column(Float, nullable=False, default=700.0, comment="Minimum trip fare")
    road_factor = Column(Float, nullable=False, default=1.3, comment="Multiplier for straight-line to road distance")
    is_active = Column(Boolean, default=True, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class Trip(Base):
    __tablename__ = "trips"

    id = Column(Integer, primary_key=True, index=True)

    # Status
    status = Column(
        String(30), nullable=False, default="requested", index=True,
        comment="requested | dispatched | driver_en_route | in_progress | completed | cancelled",
    )

    # Rider info
    rider_name = Column(String(200), nullable=True)
    rider_phone = Column(String(20), nullable=True)

    # Locations
    pickup_address = Column(String(500), nullable=True)
    pickup_lat = Column(Float, nullable=False)
    pickup_lng = Column(Float, nullable=False)
    destination_address = Column(String(500), nullable=True)
    destination_lat = Column(Float, nullable=False)
    destination_lng = Column(Float, nullable=False)

    # Assignment
    driver_id = Column(Integer, ForeignKey("drivers.id"), nullable=True)
    vehicle_id = Column(Integer, ForeignKey("vehicles.id"), nullable=True)

    # Fare
    fare_config_id = Column(Integer, ForeignKey("fare_configs.id"), nullable=True)
    estimated_distance_km = Column(Float, nullable=True)
    estimated_fare = Column(Float, nullable=True, comment="Fare estimate at creation in Naira")
    actual_distance_km = Column(Float, nullable=True)
    actual_fare = Column(Float, nullable=True, comment="Final fare at completion in Naira")
    payment_method = Column(
        String(20), nullable=True,
        comment="cash | transfer | pos",
    )
    payment_status = Column(
        String(20), default="pending",
        comment="pending | paid | waived",
    )

    # Trip notes
    notes = Column(Text, nullable=True)
    cancellation_reason = Column(Text, nullable=True)
    cancellation_fee = Column(Float, nullable=True, comment="Fee charged for cancellation")

    # Source
    created_by = Column(
        String(20), default="operator",
        comment="operator | rider",
    )
    created_by_user_id = Column(Integer, ForeignKey("users.id"), nullable=True)

    # Timestamps for each status transition
    requested_at = Column(DateTime(timezone=True), server_default=func.now())
    dispatched_at = Column(DateTime(timezone=True), nullable=True)
    driver_en_route_at = Column(DateTime(timezone=True), nullable=True)
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    cancelled_at = Column(DateTime(timezone=True), nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        Index("idx_trip_status_created", "status", "created_at"),
    )
