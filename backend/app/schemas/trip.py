"""Pydantic schemas for Trip endpoints."""

from pydantic import BaseModel
from typing import Optional
from datetime import datetime


# ─── Fare Config ───

class FareConfigCreate(BaseModel):
    name: str
    base_fare: float = 500.0
    per_km_rate: float = 150.0
    cancellation_fee: float = 300.0
    min_fare: float = 700.0
    road_factor: float = 1.3


class FareConfigResponse(BaseModel):
    id: int
    name: str
    base_fare: float
    per_km_rate: float
    cancellation_fee: float
    min_fare: float
    road_factor: float
    is_active: bool
    created_at: datetime

    class Config:
        from_attributes = True


# ─── Fare Estimate ───

class FareEstimateRequest(BaseModel):
    pickup_lat: float
    pickup_lng: float
    destination_lat: float
    destination_lng: float


class FareEstimateResponse(BaseModel):
    estimated_distance_km: float
    estimated_fare: float
    base_fare: float
    per_km_rate: float
    min_fare: float
    fare_config_name: str


# ─── Trip CRUD ───

class TripCreate(BaseModel):
    """Used by both operator dispatch and rider request."""
    rider_name: Optional[str] = None
    rider_phone: Optional[str] = None
    pickup_lat: float
    pickup_lng: float
    pickup_address: Optional[str] = None
    destination_lat: float
    destination_lng: float
    destination_address: Optional[str] = None
    payment_method: Optional[str] = None  # cash | transfer | pos
    notes: Optional[str] = None
    # Operator can pre-assign a driver; if omitted, system auto-suggests
    driver_id: Optional[int] = None


class TripDispatch(BaseModel):
    """Assign a driver/vehicle to a requested trip."""
    driver_id: int


class TripCancel(BaseModel):
    cancellation_reason: str


class TripStatusUpdate(BaseModel):
    """Advance trip to next status."""
    status: str  # driver_en_route | in_progress | completed
    actual_distance_km: Optional[float] = None  # required for completed


class TripResponse(BaseModel):
    id: int
    status: str
    rider_name: Optional[str]
    rider_phone: Optional[str]
    pickup_address: Optional[str]
    pickup_lat: float
    pickup_lng: float
    destination_address: Optional[str]
    destination_lat: float
    destination_lng: float
    driver_id: Optional[int]
    vehicle_id: Optional[int]
    estimated_distance_km: Optional[float]
    estimated_fare: Optional[float]
    actual_distance_km: Optional[float]
    actual_fare: Optional[float]
    payment_method: Optional[str]
    payment_status: str
    notes: Optional[str]
    cancellation_reason: Optional[str]
    cancellation_fee: Optional[float]
    created_by: str

    # Timestamps
    requested_at: Optional[datetime]
    dispatched_at: Optional[datetime]
    driver_en_route_at: Optional[datetime]
    started_at: Optional[datetime]
    completed_at: Optional[datetime]
    cancelled_at: Optional[datetime]
    created_at: datetime

    # Enriched fields
    driver_name: Optional[str] = None
    vehicle_plate: Optional[str] = None

    class Config:
        from_attributes = True


class TripListResponse(BaseModel):
    trips: list[TripResponse]
    total: int


class TripStats(BaseModel):
    total_trips: int
    requested: int
    dispatched: int
    in_progress: int
    completed_today: int
    cancelled_today: int
    revenue_today: float


class EligibleDriver(BaseModel):
    driver_id: int
    driver_name: str
    vehicle_id: int
    vehicle_plate: str
    vehicle_make_model: str
    current_soc: Optional[float]
    distance_to_pickup_km: Optional[float]
