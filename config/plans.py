# config/plans.py
from enum import Enum
from pydantic import BaseModel
from typing import Dict, List, Optional

class PlanType(str, Enum):
    LITE = "lite"
    PRO = "pro"

class BasePlanConfig(BaseModel):
    """Base plan configuration - defines what's AVAILABLE in each tier"""
    plan_type: PlanType
    max_agents: int
    available_services: List[str]  # Services available in this tier
    memory_stack: List[str]
    summarizer_available: bool
    human_escalation_available: bool
    model_tier: str
    max_context_length: int
    rate_limit_per_minute: int

# Base plan definitions - what's AVAILABLE in each tier
BASE_PLAN_CONFIGS = {
    PlanType.LITE: BasePlanConfig(
        plan_type=PlanType.LITE,
        max_agents=5,
        available_services=["checkpoint", "primary", "checklist", "medication", "privacy"],
        memory_stack=["redis", "mongo"],
        summarizer_available=False,
        human_escalation_available=False,
        model_tier="gemini-flash",
        max_context_length=8000,
        rate_limit_per_minute=100
    ),
    PlanType.PRO: BasePlanConfig(
        plan_type=PlanType.PRO,
        max_agents=15,
        available_services=["checkpoint", "primary", "checklist", "medication", "nutrition", "privacy"],
        memory_stack=["redis", "mongo", "pinecone"],
        summarizer_available=True,
        human_escalation_available=True,
        model_tier="gemini-pro",
        max_context_length=32000,
        rate_limit_per_minute=500
    )
}

class CustomerPlanConfig(BaseModel):
    """Actual customer configuration - what they have ENABLED"""
    identity_key: str
    plan_type: PlanType
    customer_name: str
    active: bool = True

    # Customer-specific overrides
    enabled_services: List[str]  # What they actually want enabled
    custom_agent_limit: Optional[int] = None  # Custom agent limit if different from base
    custom_rate_limit: Optional[int] = None  # Custom rate limit

    # Features they've enabled within their plan
    summarizer_enabled: bool = False
    human_escalation_enabled: bool = False

    # Custom configurations
    custom_memory_stack: Optional[List[str]] = None
    notes: Optional[str] = None

def get_base_plan_config(plan_type: PlanType) -> BasePlanConfig:
    """Get base plan configuration"""
    return BASE_PLAN_CONFIGS[plan_type]

def validate_customer_config(customer_config: CustomerPlanConfig) -> CustomerPlanConfig:
    """Validate customer config against base plan limits"""
    base_plan = get_base_plan_config(customer_config.plan_type)

    # Ensure enabled services are within available services
    valid_services = [s for s in customer_config.enabled_services
                     if s in base_plan.available_services]
    customer_config.enabled_services = valid_services

    # Ensure features are within plan limits
    if not base_plan.summarizer_available:
        customer_config.summarizer_enabled = False
    if not base_plan.human_escalation_available:
        customer_config.human_escalation_enabled = False

    # Ensure agent limits don't exceed base plan
    if customer_config.custom_agent_limit and customer_config.custom_agent_limit > base_plan.max_agents:
        customer_config.custom_agent_limit = base_plan.max_agents

    return customer_config
