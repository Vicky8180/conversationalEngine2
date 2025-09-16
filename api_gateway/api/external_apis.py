# api_gateway/api/external_apis.py
from fastapi import APIRouter, Depends, HTTPException, status
from ..src.auth.controller import AuthController
from ..src.auth.schema import JWTClaims, UserRole
from typing import Dict, Any
import httpx
import os
from datetime import datetime

router = APIRouter(prefix="/external", tags=["External APIs"])
auth_controller = AuthController()

@router.get("/plan-config")
async def get_plan_configuration(
    current_user: JWTClaims = Depends(auth_controller.get_current_user)
):
    """Get current plan configuration for the hospital"""
    from shared.shared_config import PLAN_CONFIGS

    plan_config = PLAN_CONFIGS.get(current_user.plan)
    if not plan_config:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Plan configuration not found"
        )

    return {
        "hospital_id": current_user.hospital_id,
        "plan_type": current_user.plan,
        "configuration": plan_config
    }

@router.get("/service-health")
async def check_services_health(
    current_user: JWTClaims = Depends(auth_controller.get_current_user)
):
    """Check health of all accessible services"""
    if current_user.role not in [UserRole.ADMIN, UserRole.HOSPITAL_ADMIN]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient permissions"
        )

    services = {
        "orchestrator": os.getenv("ORCHESTRATOR_URL", "http://localhost:8002"),
        "memory": os.getenv("MEMORY_URL", "http://localhost:8010"),
        "detector": os.getenv("DETECTOR_URL", "http://localhost:8014"),
        "checkpoint": os.getenv("CHECKPOINT_URL", "http://localhost:8003"),
    }

    health_status = {}

    async with httpx.AsyncClient() as client:
        for service_name, service_url in services.items():
            try:
                response = await client.get(f"{service_url}/health", timeout=5.0)
                health_status[service_name] = {
                    "status": "healthy" if response.status_code == 200 else "unhealthy",
                    "response_time": response.elapsed.total_seconds(),
                    "status_code": response.status_code
                }
            except Exception as e:
                health_status[service_name] = {
                    "status": "unreachable",
                    "error": str(e)
                }

    return health_status

@router.post("/webhook/plan-update")
async def handle_plan_update_webhook(
    webhook_data: Dict[str, Any],
    current_user: JWTClaims = Depends(auth_controller.get_current_user)
):
    """Handle plan update webhooks (for billing integration)"""
    if current_user.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required"
        )

    # Process plan update
    hospital_id = webhook_data.get("hospital_id")
    new_plan = webhook_data.get("new_plan")

    if not hospital_id or not new_plan:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing required fields: hospital_id, new_plan"
        )

    # Update hospital plan in database
    db = auth_controller.db
    result = db.hospitals.update_one(
        {"id": hospital_id},
        {"$set": {"plan": new_plan, "updated_at": datetime.utcnow()}}
    )

    if result.matched_count == 0:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Hospital not found"
        )

    return {"message": "Plan updated successfully", "hospital_id": hospital_id, "new_plan": new_plan}
