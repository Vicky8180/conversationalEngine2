


# api_gateway/src/auth/schema.py
from pydantic import BaseModel, EmailStr, validator
from typing import Optional, List, Dict, Any
from enum import Enum
from datetime import datetime

class PlanType(str, Enum):
    LITE = "lite"
    PRO = "pro"

class UserRole(str, Enum):
    ADMIN = "admin"
    HOSPITAL_ADMIN = "hospital_admin"
    DOCTOR = "doctor"
    NURSE = "nurse"
    STAFF = "staff"

class HospitalStatus(str, Enum):
    ACTIVE = "active"
    INACTIVE = "inactive"
    SUSPENDED = "suspended"
    PENDING = "pending"

# Request Models
class HospitalRegistrationRequest(BaseModel):
    email: EmailStr
    password: str
    hospital_name: str
    hospital_unique_identity: str
    phone: str
    website_link: Optional[str] = None
    plan: PlanType
    admin_name: str
    admin_role: Optional[str] = "hospital_admin"

    @validator('password')
    def validate_password(cls, v):
        if len(v) < 8:
            raise ValueError('Password must be at least 8 characters long')
        if not any(c.isupper() for c in v):
            raise ValueError('Password must contain at least one uppercase letter')
        if not any(c.islower() for c in v):
            raise ValueError('Password must contain at least one lowercase letter')
        if not any(c.isdigit() for c in v):
            raise ValueError('Password must contain at least one digit')
        return v

    @validator('hospital_unique_identity')
    def validate_identity(cls, v):
        if len(v) < 3:
            raise ValueError('Hospital identity must be at least 3 characters')
        return v.lower().replace(' ', '_')

class LoginRequest(BaseModel):
    email: EmailStr
    password: str

class PasswordUpdateRequest(BaseModel):
    current_password: str
    new_password: str

    @validator('new_password')
    def validate_new_password(cls, v):
        if len(v) < 8:
            raise ValueError('Password must be at least 8 characters long')
        if not any(c.isupper() for c in v):
            raise ValueError('Password must contain at least one uppercase letter')
        if not any(c.islower() for c in v):
            raise ValueError('Password must contain at least one lowercase letter')
        if not any(c.isdigit() for c in v):
            raise ValueError('Password must contain at least one digit')
        return v

class UserCreationRequest(BaseModel):
    email: EmailStr
    password: str
    name: str
    role: UserRole
    hospital_id: str
    department: Optional[str] = None

# Response Models
class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int

class HospitalResponse(BaseModel):
    id: str
    hospital_name: str
    hospital_unique_identity: str
    email: str
    phone: str
    website_link: Optional[str]
    plan: PlanType
    status: HospitalStatus
    created_at: datetime
    updated_at: datetime

class UserResponse(BaseModel):
    id: str
    email: str
    name: str
    role: UserRole
    hospital_id: str
    department: Optional[str]
    is_active: bool
    created_at: datetime

# Database Models
class Hospital(BaseModel):
    id: str
    hospital_name: str
    hospital_unique_identity: str
    email: str
    password_hash: str
    phone: str
    website_link: Optional[str]
    plan: PlanType
    status: HospitalStatus = HospitalStatus.ACTIVE
    created_at: datetime
    updated_at: datetime
    # Plan configuration will be dynamically loaded

class User(BaseModel):
    id: str
    email: str
    password_hash: str
    name: str
    role: UserRole
    hospital_id: str
    department: Optional[str]
    is_active: bool = True
    created_at: datetime
    updated_at: datetime
    last_login: Optional[datetime] = None

class RefreshToken(BaseModel):
    token: str
    user_id: str
    hospital_id: str
    expires_at: datetime
    is_active: bool = True

# Permission Models
class Permission(BaseModel):
    resource: str
    action: str

class RolePermissions(BaseModel):
    role: UserRole
    permissions: List[Permission]

# JWT Claims - Updated to include hospital_unique_identity
class JWTClaims(BaseModel):
    user_id: str
    hospital_id: str
    hospital_unique_identity: Optional[str] = None  # Added for billing permissions
    role: UserRole
    email: str
    plan: PlanType
    exp: int
    iat: int
    jti: str
