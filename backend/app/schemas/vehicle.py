"""Pydantic schemas for Vehicle endpoints."""

from pydantic import BaseModel
from typing import Optional
from datetime import date, datetime


class VehicleCreate(BaseModel):
    plate_number: str
    vin: str
    chassis_number: Optional[str] = None
    make: str
    model: str
    year: int
    color: Optional[str] = None
    seating_capacity: int = 4
    battery_capacity_kwh: Optional[float] = None
    range_km: Optional[float] = None
    motor_type: Optional[str] = None
    charger_type: Optional[str] = None
    registration_date: Optional[date] = None
    insurance_expiry: Optional[date] = None
    inspection_expiry: Optional[date] = None
    permit_number: Optional[str] = None
    notes: Optional[str] = None


class VehicleUpdate(BaseModel):
    plate_number: Optional[str] = None
    color: Optional[str] = None
    status: Optional[str] = None
    current_soc: Optional[float] = None
    current_mileage_km: Optional[float] = None
    assigned_driver_id: Optional[int] = None
    insurance_expiry: Optional[date] = None
    inspection_expiry: Optional[date] = None
    permit_number: Optional[str] = None
    notes: Optional[str] = None


class VehicleResponse(BaseModel):
    id: int
    plate_number: str
    vin: str
    chassis_number: Optional[str]
    make: str
    model: str
    year: int
    color: Optional[str]
    seating_capacity: int
    battery_capacity_kwh: Optional[float]
    range_km: Optional[float]
    motor_type: Optional[str]
    charger_type: Optional[str]
    status: str
    current_soc: Optional[float]
    current_mileage_km: float
    assigned_driver_id: Optional[int]
    registration_date: Optional[date]
    insurance_expiry: Optional[date]
    inspection_expiry: Optional[date]
    permit_number: Optional[str]
    notes: Optional[str]
    created_at: datetime

    class Config:
        from_attributes = True


class VehicleListResponse(BaseModel):
    vehicles: list[VehicleResponse]
    total: int


class VehicleStats(BaseModel):
    total_vehicles: int
    available: int
    assigned: int
    in_service: int
    charging: int
    maintenance: int
    out_of_service: int
    average_soc: Optional[float]
