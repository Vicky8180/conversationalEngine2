

# plan_manager/main.py
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from .models import (
    QuickValidationRequest, QuickValidationResponse,
    ServiceCheckRequest, ServiceCheckResponse,
    CustomerInfoResponse
)
from .validator import FastPlanValidator
from config.customer import get_effective_config, customer_cache
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="Fast Plan Manager",
    description="High-performance plan validation with customer customization",
    version="2.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

validator = FastPlanValidator()

@app.get("/health")
async def health_check():
    return {"status": "healthy", "service": "fast_plan_manager"}

@app.post("/validate", response_model=QuickValidationResponse)
async def validate_services(request: QuickValidationRequest):
    """Fast service validation with caching"""
    try:
        result = validator.quick_validate(request.identity_key, request.requested_services)
        return result
    except Exception as e:
        logger.error(f"Validation error: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/service-check", response_model=ServiceCheckResponse)
async def check_service(request: ServiceCheckRequest):
    """Quick single service access check"""
    try:
        allowed, reason, config = validator.check_service_access(
            request.identity_key,
            request.service_name
        )

        return ServiceCheckResponse(
            allowed=allowed,
            reason=reason,
            config=config if allowed else None
        )
    except Exception as e:
        logger.error(f"Service check error: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/customer/{identity_key}", response_model=CustomerInfoResponse)
async def get_customer_info(identity_key: str):
    """Get complete customer information"""
    config = get_effective_config(identity_key)
    if not config:
        raise HTTPException(status_code=404, detail="Customer not found")

    from config.plans import get_base_plan_config, PlanType
    base_plan = get_base_plan_config(PlanType(config["plan_type"]))

    return CustomerInfoResponse(
        customer_config=config,
        base_plan_info=base_plan.dict(),
        cache_status="cached"
    )

@app.post("/cache/invalidate/{identity_key}")
async def invalidate_customer_cache(identity_key: str):
    """Invalidate cache for specific customer"""
    customer_cache.invalidate_cache(identity_key)
    return {"message": f"Cache invalidated for {identity_key}"}

@app.post("/cache/clear")
async def clear_all_caches():
    """Clear all caches"""
    customer_cache.clear_cache()
    return {"message": "All caches cleared"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8013)
