"""Pydantic schemas for GPS Tracking endpoints."""

from pydantic import BaseModel
from typing import Optional
from datetime import datetime


class GPSDataPoint(BaseModel):
    vehicle_id: int
    latitude: float
    longitude: float
    altitude: Optional[float] = None
    heading: Optional[float] = None
    speed_kmh: Optional[float] = None
    soc_percent: Optional[float] = None
    odometer_km: Optional[float] = None
    ignition_on: Optional[bool] = None
    is_charging: Optional[bool] = False
    accuracy_meters: Optional[float] = None
    source: str = "gps"


class GPSResponse(BaseModel):
    id: int
    vehicle_id: int
    latitude: float
    longitude: float
    altitude: Optional[float]
    heading: Optional[float]
    speed_kmh: Optional[float]
    soc_percent: Optional[float]
    ignition_on: Optional[bool]
    is_charging: bool
    timestamp: datetime

    class Config:
        from_attributes = True


class VehicleLocation(BaseModel):
    vehicle_id: int
    plate_number: str
    make: str
    model: str
    status: str
    latitude: float
    longitude: float
    speed_kmh: Optional[float]
    soc_percent: Optional[float]
    heading: Optional[float]
    is_charging: bool
    driver_name: Optional[str]
    last_update: datetime


class GeofenceCreate(BaseModel):
    name: str
    description: Optional[str] = None
    fence_type: str = "circle"
    center_lat: Optional[float] = None
    center_lng: Optional[float] = None
    radius_km: Optional[float] = None
    polygon_coords: Optional[str] = None
    alert_on_entry: bool = False
    alert_on_exit: bool = True


class GeofenceResponse(BaseModel):
    id: int
    name: str
    description: Optional[str]
    fence_type: str
    center_lat: Optional[float]
    center_lng: Optional[float]
    radius_km: Optional[float]
    alert_on_entry: bool
    alert_on_exit: bool
    is_active: bool
    created_at: datetime

    class Config:
        from_attributes = True


class FleetOverview(BaseModel):
    total_vehicles: int
    vehicles_in_service: int
    vehicles_charging: int
    vehicles_available: int
    vehicles_maintenance: int
    average_fleet_soc: Optional[float]
    total_drivers: int
    active_drivers: int
    alerts_today: int
