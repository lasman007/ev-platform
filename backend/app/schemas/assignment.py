"""Pydantic schemas for Vehicle-Driver Assignment endpoints."""

from pydantic import BaseModel
from typing import Optional
from datetime import date, datetime


class AssignmentCreate(BaseModel):
    vehicle_id: int
    driver_id: int
    start_date: date
    expected_end_date: Optional[date] = None
    assignment_notes: Optional[str] = None


class AssignmentEnd(BaseModel):
    end_reason: str  # contract_ended | driver_suspended | driver_requested | admin_reassignment
    end_notes: Optional[str] = None


class AssignmentResponse(BaseModel):
    id: int
    vehicle_id: int
    driver_id: int
    start_date: date
    expected_end_date: Optional[date]
    actual_end_date: Optional[date]
    is_active: bool
    assignment_notes: Optional[str]
    end_reason: Optional[str]
    end_notes: Optional[str]
    assigned_by_user_id: Optional[int]
    ended_by_user_id: Optional[int]
    created_at: datetime

    # Joined fields (populated by the endpoint)
    vehicle_plate: Optional[str] = None
    vehicle_make_model: Optional[str] = None
    driver_name: Optional[str] = None
    driver_phone: Optional[str] = None

    class Config:
        from_attributes = True


class AssignmentListResponse(BaseModel):
    assignments: list[AssignmentResponse]
    total: int


VALID_END_REASONS = [
    "contract_ended",
    "driver_suspended",
    "driver_requested",
    "admin_reassignment",
]
