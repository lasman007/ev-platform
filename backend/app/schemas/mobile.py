"""Pydantic schemas for the mobile API layer.

These schemas define the request/response contracts for the
/api/v1/mobile/... endpoints consumed by the React Native app.
"""

from pydantic import BaseModel, EmailStr, field_validator
from typing import Optional
from datetime import datetime


# ─── Auth ───

class MobileRegisterRequest(BaseModel):
    email: EmailStr
    password: str
    full_name: str
    phone: Optional[str] = None
    role: str = "rider"  # "rider" | "driver"

    @field_validator("role")
    @classmethod
    def validate_role(cls, v: str) -> str:
        if v not in ("rider", "driver"):
            raise ValueError("role must be 'rider' or 'driver'")
        return v


class MobileLoginRequest(BaseModel):
    email: EmailStr
    password: str


class MobileUserProfile(BaseModel):
    id: int
    email: str
    full_name: str
    phone: Optional[str]
    role: str
    is_active: bool
    created_at: datetime
    # driver-specific — populated only for role="driver"
    driver_id: Optional[int] = None

    class Config:
        from_attributes = True


class MobileTokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: MobileUserProfile


class MobileRefreshRequest(BaseModel):
    refresh_token: str


# ─── Fare Estimate (re-exported for mobile namespace) ───

class MobileFareEstimateRequest(BaseModel):
    pickup_lat: float
    pickup_lng: float
    destination_lat: float
    destination_lng: float


class MobileFareEstimateResponse(BaseModel):
    estimated_distance_km: float
    estimated_fare: float
    base_fare: float
    per_km_rate: float
    min_fare: float
    fare_config_name: str


# ─── Rides (shared between rider and driver views) ───

class MobileRideRequest(BaseModel):
    pickup_lat: float
    pickup_lng: float
    pickup_address: Optional[str] = None
    destination_lat: float
    destination_lng: float
    destination_address: Optional[str] = None
    payment_method: Optional[str] = None  # cash | transfer | pos
    notes: Optional[str] = None


class MobileRideCancelRequest(BaseModel):
    cancellation_reason: str


class MobileRideStatusUpdate(BaseModel):
    """Driver advances an active ride through its lifecycle."""
    status: str  # driver_en_route | in_progress | completed
    actual_distance_km: Optional[float] = None  # required when completing

    @field_validator("status")
    @classmethod
    def validate_status(cls, v: str) -> str:
        allowed = ("driver_en_route", "in_progress", "completed")
        if v not in allowed:
            raise ValueError(f"status must be one of: {', '.join(allowed)}")
        return v


class MobileDriverSummary(BaseModel):
    """Minimal driver info returned to riders about their assigned driver."""
    driver_id: int
    full_name: str
    phone: str
    vehicle_plate: Optional[str]
    vehicle_make_model: Optional[str]
    average_rating: float
    total_trips: int
    current_lat: Optional[float] = None
    current_lng: Optional[float] = None

    class Config:
        from_attributes = True


class MobileRideResponse(BaseModel):
    """Full ride detail returned to both riders and drivers."""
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


class MobileRideListResponse(BaseModel):
    rides: list[MobileRideResponse]
    total: int


# ─── Driver location update ───

class MobileDriverLocationUpdate(BaseModel):
    latitude: float
    longitude: float
    heading: Optional[float] = None    # 0-360 degrees
    speed_kmh: Optional[float] = None
    accuracy_meters: Optional[float] = None
