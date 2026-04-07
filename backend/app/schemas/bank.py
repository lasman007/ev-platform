"""Bank schemas — request/response validation."""

from pydantic import BaseModel, Field, EmailStr, ConfigDict
from datetime import date, datetime
from typing import Optional, List, Tuple


class BankBase(BaseModel):
    """Base bank schema with common fields."""
    first_name: str = Field(..., max_length=100)
    last_name: str = Field(..., max_length=100)
    phone: str = Field(..., max_length=20)
    email: Optional[EmailStr] = None
    date_of_birth: Optional[date] = None
    address: Optional[str] = None
    profile_photo_url: Optional[str] = None
    bank_name: str = Field(..., max_length=100)
    nin: Optional[str] = Field(None, max_length=20)
    bvn: Optional[str] = Field(None, max_length=20)
    nin_verified: bool = False
    emergency_contact_name: Optional[str] = Field(None, max_length=200)
    emergency_contact_phone: Optional[str] = Field(None, max_length=20)
    notes: Optional[str] = None


class BankCreate(BankBase):
    """Schema for creating a new bank record."""
    pass


class BankUpdate(BaseModel):
    """Schema for updating a bank record."""
    first_name: Optional[str] = Field(None, max_length=100)
    last_name: Optional[str] = Field(None, max_length=100)
    phone: Optional[str] = Field(None, max_length=20)
    email: Optional[EmailStr] = None
    date_of_birth: Optional[date] = None
    address: Optional[str] = None
    profile_photo_url: Optional[str] = None
    bank_name: Optional[str] = Field(None, max_length=100)
    nin: Optional[str] = Field(None, max_length=20)
    bvn: Optional[str] = Field(None, max_length=20)
    nin_verified: Optional[bool] = None
    emergency_contact_name: Optional[str] = Field(None, max_length=200)
    emergency_contact_phone: Optional[str] = Field(None, max_length=20)
    notes: Optional[str] = None


class BankResponse(BankBase):
    """Schema for bank record response."""
    id: int
    created_at: datetime
    updated_at: datetime
    
    model_config = ConfigDict(from_attributes=True)


class BankListResponse(BaseModel):
    """Schema for paginated bank list response."""
    banks: List[BankResponse]
    total: int


class BankStats(BaseModel):
    """Schema for bank statistics."""
    total_banks: int
    verified_count: int
    unverified_count: int
    has_nin: int
    has_bvn: int
    has_emergency_contact: int
    top_banks: List[Tuple[str, int]]