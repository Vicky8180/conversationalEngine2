
# api_gateway/src/auth/routes.py
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials
from .controller import AuthController
from .schema import *

router = APIRouter(prefix="/auth", tags=["Authentication"])
auth_controller = AuthController()

@router.post("/hospital/register", response_model=TokenResponse)
async def register_hospital(request: HospitalRegistrationRequest):
    """Register a new hospital and create admin user"""
    return await auth_controller.register_hospital(request)

@router.post("/login", response_model=TokenResponse)
async def login(request: LoginRequest):
    """Login for all users (hospital admin, doctors, nurses, staff)"""
    return await auth_controller.login(request)

@router.post("/password/update")
async def update_password(
    request: PasswordUpdateRequest,
    current_user: JWTClaims = Depends(auth_controller.get_current_user)
):
    """Update user password"""
    return await auth_controller.update_password(current_user.user_id, request)

@router.post("/users", response_model=UserResponse)
async def create_user(
    request: UserCreationRequest,
    current_user: JWTClaims = Depends(auth_controller.get_current_user)
):
    """Create new user (only hospital admin can do this)"""
    if current_user.role not in [UserRole.ADMIN, UserRole.HOSPITAL_ADMIN]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient permissions"
        )

    return await auth_controller.create_user(current_user.hospital_id, request)

@router.get("/me", response_model=Dict[str, Any])
async def get_current_user_info(
    current_user: JWTClaims = Depends(auth_controller.get_current_user)
):
    """Get current user information"""
    return {
        "user_id": current_user.user_id,
        "hospital_id": current_user.hospital_id,
        "role": current_user.role,
        "email": current_user.email,
        "plan": current_user.plan
    }

@router.post("/verify-permission")
async def verify_permission(
    resource: str,
    action: str,
    current_user: JWTClaims = Depends(auth_controller.get_current_user)
):
    """Verify if current user has permission for specific resource and action"""
    has_permission = auth_controller.has_permission(current_user.role, resource, action)
    return {
        "has_permission": has_permission,
        "resource": resource,
        "action": action,
        "user_role": current_user.role
    }
