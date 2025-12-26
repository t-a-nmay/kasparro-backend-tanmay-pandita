from pydantic import BaseModel, Field, validator
from datetime import datetime
from typing import Optional, Dict, Any


class NormalizedRecord(BaseModel):
    """Unified schema for all data sources"""
    source_type: str = Field(..., description="Type of source: api, csv, rss")
    source_id: str = Field(..., description="Unique identifier from source")
    title: Optional[str] = Field(None, max_length=500)
    description: Optional[str] = None
    category: Optional[str] = Field(None, max_length=100)
    value: Optional[float] = None
    timestamp: Optional[datetime] = None
    metadata: Optional[Dict[str, Any]] = Field(default_factory=dict)
    
    @validator('source_id')
    def validate_source_id(cls, v):
        if not v or len(v.strip()) == 0:
            raise ValueError("source_id cannot be empty")
        return v.strip()
    
    @validator('value')
    def validate_value(cls, v):
        if v is not None and (v < 0 or v > 1e12):
            raise ValueError("value out of acceptable range")
        return v
    
    @validator('timestamp', pre=True)
    def parse_timestamp(cls, v):
        if v is None:
            return None
        if isinstance(v, datetime):
            return v
        if isinstance(v, str):
            try:
                return datetime.fromisoformat(v.replace('Z', '+00:00'))
            except:
                return None
        return None
    
    class Config:
        from_attributes = True


class ETLStats(BaseModel):
    """ETL statistics model"""
    source_name: str
    records_processed: int
    last_success: Optional[datetime]
    last_failure: Optional[datetime]
    last_run_status: Optional[str]
    duration_seconds: Optional[float]
    
    class Config:
        from_attributes = True


class APIResponse(BaseModel):
    """Standard API response wrapper"""
    success: bool
    data: Any
    request_id: str
    api_latency_ms: float
    timestamp: datetime = Field(default_factory=datetime.utcnow)