

# plan_manager/models.py
from pydantic import BaseModel
from typing import List, Dict, Optional

class QuickValidationRequest(BaseModel):
    identity_key: str
    requested_services: List[str]

class QuickValidationResponse(BaseModel):
    valid: bool
    message: str
    effective_config: Optional[Dict] = None
    allowed_services: List[str] = []
    denied_services: List[str] = []

class ServiceCheckRequest(BaseModel):
    identity_key: str
    service_name: str

class ServiceCheckResponse(BaseModel):
    allowed: bool
    reason: str
    config: Optional[Dict] = None

class CustomerInfoResponse(BaseModel):
    customer_config: Dict
    base_plan_info: Dict
    cache_status: str
