

# plan_manager/validator.py
from typing import List, Tuple
from config.customer import get_effective_config
from .cache_manager import validation_cache
from .models import QuickValidationResponse
from typing import Dict, List, Optional, Any

class FastPlanValidator:
    """Optimized validator with caching"""

    def quick_validate(self, identity_key: str, requested_services: List[str]) -> QuickValidationResponse:
        """Fast validation with caching"""

        # Create cache key
        cache_key = f"{identity_key}:{','.join(sorted(requested_services))}"

        # Check cache first
        cached_result = validation_cache.get_cached_validation(cache_key)
        if cached_result:
            return QuickValidationResponse(**cached_result)

        # Get customer config (this is cached at customer level)
        config = get_effective_config(identity_key)
        if not config or not config["active"]:
            result = QuickValidationResponse(
                valid=False,
                message=f"Customer not found or inactive: {identity_key}",
                allowed_services=[],
                denied_services=requested_services
            )
            validation_cache.cache_validation(cache_key, result.dict())
            return result

        # Check rate limit
        rate_allowed, remaining, reset_time = validation_cache.check_rate_limit(
            identity_key, config["rate_limit_per_minute"]
        )

        if not rate_allowed:
            result = QuickValidationResponse(
                valid=False,
                message=f"Rate limit exceeded. Reset in {reset_time} seconds.",
                allowed_services=[],
                denied_services=requested_services
            )
            # Don't cache rate limit failures
            return result

        # Validate services
        allowed_services = []
        denied_services = []

        for service in requested_services:
            if service in config["enabled_services"]:
                allowed_services.append(service)
            else:
                denied_services.append(service)

        # Check if we have too many services (agent limit)
        if len(allowed_services) > config["max_agents"]:
            # Take only the first N services
            allowed_services = allowed_services[:config["max_agents"]]
            denied_services.extend(requested_services[config["max_agents"]:])

        is_valid = len(denied_services) == 0
        message = "All services allowed" if is_valid else f"Some services denied: {denied_services}"

        result = QuickValidationResponse(
            valid=is_valid,
            message=message,
            effective_config=config,
            allowed_services=allowed_services,
            denied_services=denied_services
        )

        # Cache successful validations
        validation_cache.cache_validation(cache_key, result.dict())
        return result

    def check_service_access(self, identity_key: str, service_name: str) -> Tuple[bool, str, Dict]:
        """Quick single service check"""
        config = get_effective_config(identity_key)

        if not config:
            return False, "Customer not found", {}

        if not config["active"]:
            return False, "Customer account inactive", {}

        if service_name not in config["enabled_services"]:
            return False, f"Service '{service_name}' not enabled for customer", {}

        return True, "Access granted", {
            "model_tier": config["model_tier"],
            "memory_stack": config["memory_stack"],
            "max_context_length": config["max_context_length"]
        }
