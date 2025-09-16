# api_gateway/src/billing/schema.py
from pydantic import BaseModel, validator
from typing import Optional, List, Dict, Any
from enum import Enum
from datetime import datetime

class PlanType(str, Enum):
    LITE = "lite"
    PRO = "pro"

class ServiceType(str, Enum):
    CHECKPOINT = "checkpoint"
    PRIMARY = "primary"
    CHECKLIST = "checklist"
    MEDICATION = "medication"
    NUTRITION = "nutrition"
    PRIVACY = "privacy"

class PlanStatus(str, Enum):
    ACTIVE = "active"
    INACTIVE = "inactive"
    SUSPENDED = "suspended"

# Request Models
class PlanSelectionRequest(BaseModel):
    plan_type: PlanType
    hospital_unique_identity: str

    @validator('hospital_unique_identity')
    def validate_identity(cls, v):
        if not v or len(v.strip()) < 3:
            raise ValueError('Hospital unique identity is required and must be at least 3 characters')
        return v.strip()

class ServiceSelectionRequest(BaseModel):
    hospital_unique_identity: str
    services: List[ServiceType]

    @validator('services')
    def validate_services(cls, v):
        if not v:
            raise ValueError('At least one service must be selected')
        return list(set(v))  # Remove duplicates

# Response Models
class PlanConfigResponse(BaseModel):
    plan_type: PlanType
    max_agents: int
    available_services: List[str]
    memory_stack: List[str]
    summarizer_available: bool
    human_escalation_available: bool
    model_tier: str
    max_context_length: int
    rate_limit_per_minute: int

class AvailableServicesResponse(BaseModel):
    services: List[Dict[str, str]]

class HospitalPlanResponse(BaseModel):
    id: str
    hospital_id: str
    hospital_unique_identity: str
    plan_type: PlanType
    status: PlanStatus
    max_agents: int
    available_services: List[str]
    selected_services: List[str]
    memory_stack: List[str]
    summarizer_available: bool
    human_escalation_available: bool
    model_tier: str
    max_context_length: int
    rate_limit_per_minute: int
    created_at: datetime
    updated_at: datetime

# Database Models
class HospitalPlan(BaseModel):
    id: str
    hospital_id: str
    hospital_unique_identity: str
    plan_type: PlanType
    status: PlanStatus = PlanStatus.ACTIVE
    max_agents: int
    available_services: List[str]
    selected_services: List[str] = []
    memory_stack: List[str]
    summarizer_available: bool
    human_escalation_available: bool
    model_tier: str
    max_context_length: int
    rate_limit_per_minute: int
    created_at: datetime
    updated_at: datetime

class PlanUpdateHistory(BaseModel):
    id: str
    hospital_id: str
    previous_plan: PlanType
    new_plan: PlanType
    changed_by: str
    reason: Optional[str] = None
    created_at: datetime
