"""Audit log — tracks all significant platform actions."""

from sqlalchemy import Column, Integer, String, Text, DateTime, func
from app.core.database import Base


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, nullable=True, comment="User who performed the action")
    action = Column(String(100), nullable=False, index=True)
    resource_type = Column(String(50), nullable=False, comment="vehicle | driver | user | geofence")
    resource_id = Column(Integer, nullable=True)
    details = Column(Text, nullable=True, comment="JSON string of change details")
    ip_address = Column(String(50), nullable=True)
    timestamp = Column(DateTime(timezone=True), server_default=func.now(), index=True)
