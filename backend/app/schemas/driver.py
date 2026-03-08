"""Pydantic schemas for Driver endpoints."""

from pydantic import BaseModel
from typing import Optional
from datetime import date, datetime


class DriverCreate(BaseModel):
    first_name: str
    last_name: str
    phone: str
    email: Optional[str] = None
    date_of_birth: Optional[date] = None
    address: Optional[str] = None
    nin: Optional[str] = None
    bvn: Optional[str] = None
    drivers_license_number: Optional[str] = None
    drivers_license_expiry: Optional[date] = None
    contract_type: Optional[str] = None
    monthly_rental_amount: Optional[float] = None
    emergency_contact_name: Optional[str] = None
    emergency_contact_phone: Optional[str] = None
    notes: Optional[str] = None


class DriverUpdate(BaseModel):
    phone: Optional[str] = None
    email: Optional[str] = None
    address: Optional[str] = None
    nin: Optional[str] = None
    bvn: Optional[str] = None
    drivers_license_number: Optional[str] = None
    drivers_license_expiry: Optional[date] = None
    contract_start_date: Optional[date] = None
    contract_end_date: Optional[date] = None
    contract_type: Optional[str] = None
    monthly_rental_amount: Optional[float] = None
    emergency_contact_name: Optional[str] = None
    emergency_contact_phone: Optional[str] = None
    notes: Optional[str] = None


class DriverResponse(BaseModel):
    id: int
    first_name: str
    last_name: str
    phone: str
    email: Optional[str]
    date_of_birth: Optional[date]
    address: Optional[str]
    nin: Optional[str]
    drivers_license_number: Optional[str]
    drivers_license_expiry: Optional[date]
    nin_verified: bool
    license_verified: bool
    status: str
    contract_type: Optional[str]
    contract_start_date: Optional[date]
    contract_end_date: Optional[date]
    monthly_rental_amount: Optional[float]
    credit_score: int
    total_trips: int
    total_distance_km: float
    average_rating: float
    created_at: datetime

    class Config:
        from_attributes = True


class DriverListResponse(BaseModel):
    drivers: list[DriverResponse]
    total: int


class DriverStats(BaseModel):
    total_drivers: int
    active: int
    pending: int
    suspended: int
    inactive: int
