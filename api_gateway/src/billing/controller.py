# api_gateway/src/billing/controller.py
from fastapi import HTTPException, status
from pymongo import MongoClient
from pymongo.errors import DuplicateKeyError
from typing import List, Dict, Optional
from datetime import datetime
import uuid
from bson import ObjectId

from .schema import (
    PlanType, ServiceType, PlanStatus,
    PlanSelectionRequest, ServiceSelectionRequest,
    PlanConfigResponse, AvailableServicesResponse, HospitalPlanResponse,
    HospitalPlan, PlanUpdateHistory
)
from ...config.db import get_database
from shared.shared_config import PLAN_CONFIGS

class BillingController:
    def __init__(self):
        self.db = get_database()
        self.hospital_plans_collection = self.db.hospital_plans
        self.hospitals_collection = self.db.hospitals
        self.plan_history_collection = self.db.plan_update_history

        # Create indexes for better performance
        self._create_indexes()

    def _create_indexes(self):
        """Create database indexes for optimal performance"""
        try:
            self.hospital_plans_collection.create_index("hospital_unique_identity", unique=True)
            self.hospital_plans_collection.create_index("hospital_id")
            self.hospital_plans_collection.create_index("plan_type")
            self.hospital_plans_collection.create_index("status")
        except Exception:
            pass  # Indexes might already exist

    def get_plan_types(self) -> Dict[str, PlanConfigResponse]:
        """Get all available plan types with their configurations"""
        try:
            plan_configs = {}
            for plan_type, config in PLAN_CONFIGS.items():
                plan_configs[plan_type.value] = PlanConfigResponse(
                    plan_type=plan_type,
                    **config
                )
            return plan_configs
        except Exception as e:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Error retrieving plan configurations: {str(e)}"
            )

    def get_available_services(self) -> AvailableServicesResponse:
        """Get list of all available services"""
        try:
            services = []
            for service in ServiceType:
                services.append({
                    "name": service.value,
                    "display_name": service.value.replace("_", " ").title()
                })

            return AvailableServicesResponse(services=services)
        except Exception as e:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Error retrieving available services: {str(e)}"
            )

    def select_plan(self, request: PlanSelectionRequest, user_id: str) -> HospitalPlanResponse:
        """Select and create a plan for a hospital"""
        try:
            # Verify hospital exists and get hospital_id
            hospital = self.hospitals_collection.find_one({
                "hospital_unique_identity": request.hospital_unique_identity
            })

            if not hospital:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Hospital with provided unique identity not found"
                )

            # Get plan configuration
            if request.plan_type not in PLAN_CONFIGS:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Invalid plan type"
                )

            plan_config = PLAN_CONFIGS[request.plan_type]

            # Check if plan already exists
            existing_plan = self.hospital_plans_collection.find_one({
                "hospital_unique_identity": request.hospital_unique_identity
            })

            current_time = datetime.utcnow()
            plan_data = {
                "hospital_id": str(hospital["_id"]),
                "hospital_unique_identity": request.hospital_unique_identity,
                "plan_type": request.plan_type.value,
                "status": PlanStatus.ACTIVE.value,
                "selected_services": [],
                "created_at": current_time,
                "updated_at": current_time,
                **plan_config
            }

            if existing_plan:
                # Update existing plan
                old_plan_type = existing_plan.get("plan_type")

                # Create history record
                if old_plan_type != request.plan_type.value:
                    self._create_plan_history(
                        hospital_id=str(hospital["_id"]),
                        previous_plan=old_plan_type,
                        new_plan=request.plan_type.value,
                        changed_by=user_id,
                        reason="Plan type change"
                    )

                # Update plan
                self.hospital_plans_collection.update_one(
                    {"_id": existing_plan["_id"]},
                    {"$set": plan_data}
                )
                plan_data["id"] = str(existing_plan["_id"])
            else:
                # Create new plan
                plan_data["id"] = str(uuid.uuid4())
                result = self.hospital_plans_collection.insert_one(plan_data)
                plan_data["id"] = str(result.inserted_id)

            # Update hospital's plan reference
            self.hospitals_collection.update_one(
                {"_id": hospital["_id"]},
                {"$set": {
                    "plan": request.plan_type.value,
                    "updated_at": current_time
                }}
            )

            return HospitalPlanResponse(**plan_data)

        except HTTPException:
            raise
        except Exception as e:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Error selecting plan: {str(e)}"
            )

    def select_services(self, request: ServiceSelectionRequest, user_id: str) -> HospitalPlanResponse:
        """Select services for a hospital's plan"""
        try:
            # Get hospital plan
            hospital_plan = self.hospital_plans_collection.find_one({
                "hospital_unique_identity": request.hospital_unique_identity
            })

            if not hospital_plan:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Hospital plan not found. Please select a plan first."
                )

            # Validate services against available services for the plan
            available_services = hospital_plan.get("available_services", [])
            requested_services = [service.value for service in request.services]

            invalid_services = [s for s in requested_services if s not in available_services]
            if invalid_services:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Invalid services for this plan: {', '.join(invalid_services)}"
                )

            # Update selected services
            current_time = datetime.utcnow()
            self.hospital_plans_collection.update_one(
                {"_id": hospital_plan["_id"]},
                {"$set": {
                    "selected_services": requested_services,
                    "updated_at": current_time
                }}
            )

            # Get updated plan
            updated_plan = self.hospital_plans_collection.find_one({
                "_id": hospital_plan["_id"]
            })

            updated_plan["id"] = str(updated_plan["_id"])
            return HospitalPlanResponse(**updated_plan)

        except HTTPException:
            raise
        except Exception as e:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Error selecting services: {str(e)}"
            )

    def get_hospital_plan(self, hospital_id: str) -> Optional[HospitalPlanResponse]:
        """Get hospital plan details by hospital_id"""
        try:
            # First try to find by hospital_id
            hospital_plan = self.hospital_plans_collection.find_one({
                "hospital_id": hospital_id
            })

            # If not found, try to find hospital by _id and then get plan
            if not hospital_plan:
                try:
                    hospital = self.hospitals_collection.find_one({"_id": ObjectId(hospital_id)})
                    if hospital:
                        hospital_plan = self.hospital_plans_collection.find_one({
                            "hospital_unique_identity": hospital["hospital_unique_identity"]
                        })
                except:
                    pass

            if not hospital_plan:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Hospital plan not found"
                )

            hospital_plan["id"] = str(hospital_plan["_id"])
            return HospitalPlanResponse(**hospital_plan)

        except HTTPException:
            raise
        except Exception as e:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Error retrieving hospital plan: {str(e)}"
            )

    def _create_plan_history(self, hospital_id: str, previous_plan: str, new_plan: str, changed_by: str, reason: str = None):
        """Create plan update history record"""
        try:
            history_data = {
                "id": str(uuid.uuid4()),
                "hospital_id": hospital_id,
                "previous_plan": previous_plan,
                "new_plan": new_plan,
                "changed_by": changed_by,
                "reason": reason,
                "created_at": datetime.utcnow()
            }
            self.plan_history_collection.insert_one(history_data)
        except Exception:
            # Don't fail the main operation if history logging fails
            pass
