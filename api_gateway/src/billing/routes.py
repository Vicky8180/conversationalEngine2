# # api_gateway/src/billing/routes.py
# from fastapi import APIRouter, Depends, HTTPException, status, Request
# from typing import Dict, Optional

# from .controller import BillingController
# from .schema import (
#     PlanSelectionRequest, ServiceSelectionRequest,
#     PlanConfigResponse, AvailableServicesResponse, HospitalPlanResponse
# )
# from ..auth.schema import JWTClaims, UserRole

# router = APIRouter(prefix="/billing", tags=["billing"])

# def get_billing_controller():
#     return BillingController()

# def get_current_user(request: Request) -> JWTClaims:
#     """Get current user from request state (set by auth middleware)"""
#     if not hasattr(request.state, 'user'):
#         raise HTTPException(
#             status_code=status.HTTP_401_UNAUTHORIZED,
#             detail="Authentication required"
#         )
#     return request.state.user

# def check_admin_or_hospital_admin(user: JWTClaims):
#     """Check if user has admin or hospital admin permissions"""
#     if user.role not in [UserRole.ADMIN, UserRole.HOSPITAL_ADMIN]:
#         raise HTTPException(
#             status_code=status.HTTP_403_FORBIDDEN,
#             detail="Insufficient permissions. Admin or Hospital Admin role required."
#         )

# @router.get("/plans", response_model=Dict[str, PlanConfigResponse])
# async def get_plan_types(
#     request: Request,
#     controller: BillingController = Depends(get_billing_controller)
# ):
#     """
#     Get all available plan types with their configurations.

#     Returns detailed information about LITE and PRO plans including:
#     - Maximum agents allowed
#     - Available services
#     - Memory stack configuration
#     - Feature availability
#     - Rate limits
#     """
#     user = get_current_user(request)
#     return controller.get_plan_types()

# @router.get("/services", response_model=AvailableServicesResponse)
# async def get_available_services(
#     request: Request,
#     controller: BillingController = Depends(get_billing_controller)
# ):
#     """
#     Get list of all available services that can be selected for hospital plans.

#     Returns service names and display names for UI purposes.
#     """
#     user = get_current_user(request)
#     return controller.get_available_services()

# @router.post("/plan/select", response_model=HospitalPlanResponse)
# async def select_plan(
#     request: Request,
#     plan_request: PlanSelectionRequest,
#     controller: BillingController = Depends(get_billing_controller)
# ):
#     """
#     Select a plan type for a hospital.

#     This endpoint:
#     - Creates or updates the hospital's plan configuration
#     - Updates the hospital record with the selected plan
#     - Maintains plan change history

#     Required permissions: Admin or Hospital Admin
#     """
#     user = get_current_user(request)
#     check_admin_or_hospital_admin(user)

#     # Additional validation: Hospital admins can only manage their own hospital
#     if user.role == UserRole.HOSPITAL_ADMIN:
#         # Get hospital info from user context
#         if hasattr(user, 'hospital_unique_identity'):
#             if user.hospital_unique_identity != plan_request.hospital_unique_identity:
#                 raise HTTPException(
#                     status_code=status.HTTP_403_FORBIDDEN,
#                     detail="Hospital admins can only manage their own hospital plan"
#                 )

#     return controller.select_plan(plan_request, user.user_id)

# @router.post("/services/select", response_model=HospitalPlanResponse)
# async def select_services(
#     request: Request,
#     service_request: ServiceSelectionRequest,
#     controller: BillingController = Depends(get_billing_controller)
# ):
#     """
#     Select services for a hospital's plan.

#     This endpoint:
#     - Updates the selected services for a hospital's plan
#     - Validates services are available for the current plan type
#     - Only allows services that are included in the plan configuration

#     Required permissions: Admin or Hospital Admin
#     """
#     user = get_current_user(request)
#     check_admin_or_hospital_admin(user)

#     # Additional validation: Hospital admins can only manage their own hospital
#     if user.role == UserRole.HOSPITAL_ADMIN:
#         if hasattr(user, 'hospital_unique_identity'):
#             if user.hospital_unique_identity != service_request.hospital_unique_identity:
#                 raise HTTPException(
#                     status_code=status.HTTP_403_FORBIDDEN,
#                     detail="Hospital admins can only manage their own hospital services"
#                 )

#     return controller.select_services(service_request, user.user_id)

# @router.get("/plan/{hospital_id}", response_model=HospitalPlanResponse)
# async def get_hospital_plan(
#     hospital_id: str,
#     request: Request,
#     controller: BillingController = Depends(get_billing_controller)
# ):
#     """
#     Get detailed plan information for a specific hospital.

#     Returns comprehensive plan details including:
#     - Plan type and status
#     - Available and selected services
#     - Configuration limits and features
#     - Plan history and metadata

#     Required permissions: Admin, Hospital Admin, or staff from the same hospital
#     """
#     user = get_current_user(request)

#     # Permission check: Users can only access their own hospital's plan
#     if user.role not in [UserRole.ADMIN]:
#         if user.hospital_id != hospital_id:
#             raise HTTPException(
#                 status_code=status.HTTP_403_FORBIDDEN,
#                 detail="Access denied. You can only view your own hospital's plan."
#             )

#     return controller.get_hospital_plan(hospital_id)

# @router.get("/plan/current", response_model=HospitalPlanResponse)
# async def get_current_hospital_plan(
#     request: Request,
#     controller: BillingController = Depends(get_billing_controller)
# ):
#     """
#     Get the current user's hospital plan details.

#     A convenience endpoint that returns the plan for the authenticated user's hospital.
#     """
#     user = get_current_user(request)
#     return controller.get_hospital_plan(user.hospital_id)




# api_gateway/src/billing/routes.py
from fastapi import APIRouter, Depends, HTTPException, status
from typing import Dict, Optional

from .controller import BillingController
from .schema import (
    PlanSelectionRequest, ServiceSelectionRequest,
    PlanConfigResponse, AvailableServicesResponse, HospitalPlanResponse
)
from ..auth.schema import JWTClaims, UserRole
from ..auth.controller import AuthController

router = APIRouter(prefix="/billing", tags=["billing"])
auth_controller = AuthController()

def get_billing_controller():
    return BillingController()

def check_admin_or_hospital_admin(user: JWTClaims):
    """Check if user has admin or hospital admin permissions"""
    if user.role not in [UserRole.ADMIN, UserRole.HOSPITAL_ADMIN]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient permissions. Admin or Hospital Admin role required."
        )

@router.get("/plans", response_model=Dict[str, PlanConfigResponse])
async def get_plan_types(
    controller: BillingController = Depends(get_billing_controller),
    current_user: JWTClaims = Depends(auth_controller.get_current_user)
):
    """
    Get all available plan types with their configurations.

    Returns detailed information about LITE and PRO plans including:
    - Maximum agents allowed
    - Available services
    - Memory stack configuration
    - Feature availability
    - Rate limits
    """
    return controller.get_plan_types()

@router.get("/services", response_model=AvailableServicesResponse)
async def get_available_services(
    controller: BillingController = Depends(get_billing_controller),
    current_user: JWTClaims = Depends(auth_controller.get_current_user)
):
    """
    Get list of all available services that can be selected for hospital plans.

    Returns service names and display names for UI purposes.
    """
    return controller.get_available_services()

@router.post("/plan/select", response_model=HospitalPlanResponse)
async def select_plan(
    plan_request: PlanSelectionRequest,
    controller: BillingController = Depends(get_billing_controller),
    current_user: JWTClaims = Depends(auth_controller.get_current_user)
):
    """
    Select a plan type for a hospital.

    This endpoint:
    - Creates or updates the hospital's plan configuration
    - Updates the hospital record with the selected plan
    - Maintains plan change history

    Required permissions: Admin or Hospital Admin
    """
    check_admin_or_hospital_admin(current_user)
    print("Current User Role:", current_user)

    # Additional validation: Hospital admins can only manage their own hospital
    if current_user.role == UserRole.HOSPITAL_ADMIN:
        # Get hospital info from user context
        if hasattr(current_user, 'hospital_unique_identity'):
            print(current_user.hospital_unique_identity, "   ","vicky", "   " ,plan_request.hospital_unique_identity)
            if current_user.hospital_unique_identity != plan_request.hospital_unique_identity:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Hospital admins can only manage their own hospital plan"
                )

    return controller.select_plan(plan_request, current_user.user_id)

@router.post("/services/select", response_model=HospitalPlanResponse)
async def select_services(
    service_request: ServiceSelectionRequest,
    controller: BillingController = Depends(get_billing_controller),
    current_user: JWTClaims = Depends(auth_controller.get_current_user)
):
    """
    Select services for a hospital's plan.

    This endpoint:
    - Updates the selected services for a hospital's plan
    - Validates services are available for the current plan type
    - Only allows services that are included in the plan configuration

    Required permissions: Admin or Hospital Admin
    """
    check_admin_or_hospital_admin(current_user)

    # Additional validation: Hospital admins can only manage their own hospital
    if current_user.role == UserRole.HOSPITAL_ADMIN:
        if hasattr(current_user, 'hospital_unique_identity'):
            if current_user.hospital_unique_identity != service_request.hospital_unique_identity:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Hospital admins can only manage their own hospital services"
                )

    return controller.select_services(service_request, current_user.user_id)

@router.get("/plan/{hospital_id}", response_model=HospitalPlanResponse)
async def get_hospital_plan(
    hospital_id: str,
    controller: BillingController = Depends(get_billing_controller),
    current_user: JWTClaims = Depends(auth_controller.get_current_user)
):
    """
    Get detailed plan information for a specific hospital.

    Returns comprehensive plan details including:
    - Plan type and status
    - Available and selected services
    - Configuration limits and features
    - Plan history and metadata

    Required permissions: Admin, Hospital Admin, or staff from the same hospital
    """
    # Permission check: Users can only access their own hospital's plan
    if current_user.role not in [UserRole.HOSPITAL_ADMIN]:
        if current_user.hospital_id != hospital_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied. You can only view your own hospital's plan."
            )

    return controller.get_hospital_plan(hospital_id)

@router.get("/plan/current", response_model=HospitalPlanResponse)
async def get_current_hospital_plan(
    controller: BillingController = Depends(get_billing_controller),
    current_user: JWTClaims = Depends(auth_controller.get_current_user)
):
    """
    Get the current user's hospital plan details.

    A convenience endpoint that returns the plan for the authenticated user's hospital.
    """
    return controller.get_hospital_plan(current_user.hospital_id)
