from pydantic import BaseModel, Field, EmailStr, validator
from typing import Optional, List, Dict, Any
from datetime import datetime
from enum import Enum


class LeadSource(str, Enum):
    GOOGLE_MAPS = "google_maps"
    YELP = "yelp"
    HUNTER = "hunter"
    CLEARBIT = "clearbit"
    MOCK = "mock"
    MANUAL = "manual"


class LeadStatus(str, Enum):
    NEW = "new"
    ENRICHING = "enriching"
    ENRICHED = "enriched"
    VERIFIED = "verified"
    INVALID = "invalid"


class DiscoveryQuery(BaseModel):
    """Fast discovery request"""
    industry: str = Field(..., min_length=2, max_length=100, description="Industry type")
    location: str = Field(..., min_length=2, max_length=100, description="Location")
    limit: int = Field(default=100, ge=10, le=500, description="Number of results")
    use_cache: bool = Field(default=True, description="Use cached results")
    
    @validator("industry", "location")
    def clean_text(cls, v):
        return v.strip()


class LeadModel(BaseModel):
    """Lead data model"""
    company_name: str
    website: Optional[str] = None
    email: Optional[EmailStr] = None
    phone: Optional[str] = None
    
    address: Optional[str] = None
    city: Optional[str] = None
    country: Optional[str] = None
    location: Optional[str] = None
    
    industry: Optional[str] = None
    description: Optional[str] = None
    
    confidence_score: float = Field(default=0.5, ge=0.0, le=1.0)
    source: LeadSource = LeadSource.MOCK
    status: LeadStatus = LeadStatus.NEW
    
    domain_hash: Optional[str] = None
    created_at: Optional[datetime] = None

    class Config:
        use_enum_values = True


class DiscoveryResponse(BaseModel):
    """Discovery API response"""
    success: bool
    companies: List[Dict[str, Any]]
    total: int
    time_taken: float
    cached: bool
    message: str = ""
    enrichment_job_id: Optional[str] = None


class JobStatusResponse(BaseModel):
    """Job status response"""
    job_id: str
    status: str
    progress: int = 0
    total: int = 100
    message: str = ""
    result: Optional[Dict[str, Any]] = None


class APIResponse(BaseModel):
    """Generic API response"""
    success: bool
    message: str
    data: Optional[Any] = None


