# config/customer.py
import time
from typing import Dict, Optional
from .plans import CustomerPlanConfig, PlanType, get_base_plan_config, validate_customer_config

# Customer database - in production, this would be from database
CUSTOMER_DATABASE = {
    "hospital_abc_123": CustomerPlanConfig(
        identity_key="hospital_abc_123",
        plan_type=PlanType.PRO,
        customer_name="ABC General Hospital",
        enabled_services=["checkpoint", "detector", "checklist", "medication", "nutrition"],
        summarizer_enabled=True,
        human_escalation_enabled=True,
        custom_agent_limit=10,
        notes="Full service hospital"
    ),

    "clinic_xyz_456": CustomerPlanConfig(
        identity_key="clinic_xyz_456",
        plan_type=PlanType.LITE,
        customer_name="XYZ Family Clinic",
        enabled_services=["checkpoint", "detector", "checklist", "medication"],
        summarizer_enabled=False,
        human_escalation_enabled=False,
        notes="Basic family clinic setup"
    ),

    "cardiology_clinic_789": CustomerPlanConfig(
        identity_key="cardiology_clinic_789",
        plan_type=PlanType.PRO,
        customer_name="Heart Care Specialists",
        enabled_services=["checkpoint", "detector", "medication", "privacy"],  # No nutrition, no checklist
        summarizer_enabled=True,
        human_escalation_enabled=False,  # They don't want human escalation
        custom_agent_limit=5,  # Lower than PRO max
        notes="Specialized cardiology clinic"
    ),

    "demo_lite_999": CustomerPlanConfig(
        identity_key="demo_lite_999",
        plan_type=PlanType.LITE,
        customer_name="Demo Account",
        enabled_services=["checkpoint", "detector", "checklist"],  # Very limited
        custom_rate_limit=50,  # Half the normal LITE limit
        notes="Demo account with limited access"
    )
}

class CustomerConfigCache:
    """In-memory cache for customer configurations to avoid DB hits"""

    def __init__(self, cache_ttl_seconds: int = 300):  # 5 minute cache
        self._cache: Dict[str, Dict] = {}
        self._cache_ttl = cache_ttl_seconds

    def get_customer_config(self, identity_key: str) -> Optional[CustomerPlanConfig]:
        """Get customer config with caching"""
        current_time = time.time()

        # Check cache first
        if identity_key in self._cache:
            cache_entry = self._cache[identity_key]
            if current_time - cache_entry['timestamp'] < self._cache_ttl:
                return cache_entry['config']

        # Cache miss or expired - fetch from "database"
        customer_config = self._fetch_from_database(identity_key)

        if customer_config:
            # Validate and cache
            validated_config = validate_customer_config(customer_config)
            self._cache[identity_key] = {
                'config': validated_config,
                'timestamp': current_time
            }
            return validated_config

        return None

    def _fetch_from_database(self, identity_key: str) -> Optional[CustomerPlanConfig]:
        """Simulate database fetch - replace with actual DB call"""
        return CUSTOMER_DATABASE.get(identity_key)

    def invalidate_cache(self, identity_key: str):
        """Invalidate cache for specific customer"""
        if identity_key in self._cache:
            del self._cache[identity_key]

    def clear_cache(self):
        """Clear entire cache"""
        self._cache.clear()

# Global cache instance
customer_cache = CustomerConfigCache()

def get_customer_config(identity_key: str) -> Optional[CustomerPlanConfig]:
    """Get customer configuration (cached)"""
    return customer_cache.get_customer_config(identity_key)

def get_effective_config(identity_key: str) -> Optional[Dict]:
    """Get effective configuration combining base plan + customer customizations"""
    customer_config = get_customer_config(identity_key)
    if not customer_config:
        return None

    base_plan = get_base_plan_config(customer_config.plan_type)

    return {
        "identity_key": customer_config.identity_key,
        "customer_name": customer_config.customer_name,
        "plan_type": customer_config.plan_type.value,
        "active": customer_config.active,

        # Effective limits (customer override or base plan)
        "max_agents": customer_config.custom_agent_limit or base_plan.max_agents,
        "rate_limit_per_minute": customer_config.custom_rate_limit or base_plan.rate_limit_per_minute,
        "max_context_length": base_plan.max_context_length,

        # Services and features
        "enabled_services": customer_config.enabled_services,
        "available_services": base_plan.available_services,

        # Memory and processing
        "memory_stack": customer_config.custom_memory_stack or base_plan.memory_stack,
        "model_tier": base_plan.model_tier,

        # Optional features
        "summarizer_enabled": customer_config.summarizer_enabled,
        "human_escalation_enabled": customer_config.human_escalation_enabled,

        # Metadata
        "notes": customer_config.notes
    }
