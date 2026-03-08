"""GPS tracking model — real-time and historical location data."""

from sqlalchemy import (
    Column, Integer, Float, String, DateTime, Boolean,
    ForeignKey, func, Index,
)
from app.core.database import Base


class GPSTracking(Base):
    __tablename__ = "gps_tracking"

    id = Column(Integer, primary_key=True, index=True)
    vehicle_id = Column(Integer, ForeignKey("vehicles.id"), nullable=False, index=True)

    # Position
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    altitude = Column(Float, nullable=True)
    heading = Column(Float, nullable=True, comment="Direction in degrees 0-360")
    speed_kmh = Column(Float, nullable=True)

    # EV telemetry (when available)
    soc_percent = Column(Float, nullable=True, comment="State of Charge at this point")
    odometer_km = Column(Float, nullable=True)

    # Status
    ignition_on = Column(Boolean, nullable=True)
    is_charging = Column(Boolean, default=False)

    # Meta
    accuracy_meters = Column(Float, nullable=True)
    source = Column(String(50), default="gps", comment="gps | network | simulated")

    timestamp = Column(DateTime(timezone=True), server_default=func.now(), index=True)

    __table_args__ = (
        Index("idx_gps_vehicle_time", "vehicle_id", "timestamp"),
    )


class Geofence(Base):
    __tablename__ = "geofences"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(200), nullable=False)
    description = Column(String(500), nullable=True)
    fence_type = Column(
        String(50), default="circle",
        comment="circle | polygon"
    )

    # For circle fences
    center_lat = Column(Float, nullable=True)
    center_lng = Column(Float, nullable=True)
    radius_km = Column(Float, nullable=True)

    # For polygon fences (stored as JSON string of coordinate pairs)
    polygon_coords = Column(String(5000), nullable=True)

    # Behavior
    alert_on_entry = Column(Boolean, default=False)
    alert_on_exit = Column(Boolean, default=True)
    is_active = Column(Boolean, default=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())


class GeofenceAlert(Base):
    __tablename__ = "geofence_alerts"

    id = Column(Integer, primary_key=True, index=True)
    geofence_id = Column(Integer, ForeignKey("geofences.id"), nullable=False)
    vehicle_id = Column(Integer, ForeignKey("vehicles.id"), nullable=False)
    alert_type = Column(String(20), comment="entry | exit")
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    acknowledged = Column(Boolean, default=False)
    timestamp = Column(DateTime(timezone=True), server_default=func.now())
