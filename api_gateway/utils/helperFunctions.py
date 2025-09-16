# api_gateway/utils/helperFunctions.py
import uuid
import secrets
from datetime import datetime
from typing import Dict, Any

def generate_unique_id(prefix: str = "") -> str:
    """Generate unique ID with optional prefix"""
    unique_id = str(uuid.uuid4()).replace("-", "")[:12]
    return f"{prefix}_{unique_id}" if prefix else unique_id

def generate_api_key() -> str:
    """Generate secure API key"""
    return secrets.token_urlsafe(32)

def sanitize_input(data: Dict[str, Any]) -> Dict[str, Any]:
    """Sanitize input data"""
    if isinstance(data, dict):
        return {k: sanitize_input(v) if isinstance(v, (dict, list)) else str(v).strip()
                for k, v in data.items()}
    elif isinstance(data, list):
        return [sanitize_input(item) for item in data]
    return data

def format_datetime(dt: datetime) -> str:
    """Format datetime to ISO string"""
    return dt.isoformat()



# def validate_plan_permissions(plan_type: str, requested_services: list) -> bool:
#     """Validate if requested services are allowed for the plan"""
#     from ..src.auth.schema import PlanType
#     from ..src.auth.schema import BASE_PLAN_CONFIGS

#     plan_config = BASE_PLAN_CONFIGS.get(PlanType(plan_type))
#     if not plan_config:
#         return False

#     return all(service in plan_config.available_services for service in requested_services)

