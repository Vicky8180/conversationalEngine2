
# api_gateway/src/auth/controller.py
from fastapi import HTTPException, status, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from passlib.context import CryptContext
from jose import JWTError, jwt
from datetime import datetime, timedelta
from typing import Optional, Dict, Any, List
import secrets
import uuid
from .schema import *
from ...config.db import get_database
from ...utils.helperFunctions import generate_unique_id
import os

security = HTTPBearer()
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

class AuthController:
    def __init__(self):
        self.db = get_database()
        self.secret_key = os.getenv("JWT_SECRET_KEY", "your-secret-key-change-in-production")
        self.algorithm = "HS256"
        self.access_token_expire_minutes = 30
        self.refresh_token_expire_days = 7

        # Role-based permissions
        self.role_permissions = {
            UserRole.ADMIN: [
                Permission(resource="*", action="*")
            ],
            UserRole.HOSPITAL_ADMIN: [
                Permission(resource="hospital", action="*"),
                Permission(resource="users", action="*"),
                Permission(resource="agents", action="*"),
                Permission(resource="billing", action="read"),
                Permission(resource="analytics", action="read")
            ],
            UserRole.DOCTOR: [
                Permission(resource="patients", action="*"),
                Permission(resource="agents", action="use"),
                Permission(resource="medical_records", action="*"),
                Permission(resource="reports", action="read")
            ],
            UserRole.NURSE: [
                Permission(resource="patients", action="read"),
                Permission(resource="patients", action="update"),
                Permission(resource="agents", action="use"),
                Permission(resource="medical_records", action="read"),
                Permission(resource="medication", action="*")
            ],
            UserRole.STAFF: [
                Permission(resource="patients", action="read"),
                Permission(resource="agents", action="use"),
                Permission(resource="appointments", action="*")
            ]
        }

    def hash_password(self, password: str) -> str:
        return pwd_context.hash(password)

    def verify_password(self, plain_password: str, hashed_password: str) -> bool:
        return pwd_context.verify(plain_password, hashed_password)

    def create_access_token(self, user_id: str, hospital_id: str, role: UserRole,
                          email: str, plan: PlanType, hospital_unique_identity:str) -> str:
        expire = datetime.utcnow() + timedelta(minutes=self.access_token_expire_minutes)
        claims = {
            "user_id": user_id,
            "hospital_id": hospital_id,
            "hospital_unique_identity":hospital_unique_identity,
            "role": role.value,
            "email": email,
            "plan": plan.value,
            "exp": expire,
            "iat": datetime.utcnow(),
            "jti": str(uuid.uuid4())
        }
        return jwt.encode(claims, self.secret_key, algorithm=self.algorithm)

    def create_refresh_token(self, user_id: str, hospital_id: str) -> str:
        expire = datetime.utcnow() + timedelta(days=self.refresh_token_expire_days)
        token = secrets.token_urlsafe(32)

        refresh_token = RefreshToken(
            token=token,
            user_id=user_id,
            hospital_id=hospital_id,
            expires_at=expire
        )

        # Store in database
        self.db.refresh_tokens.insert_one(refresh_token.dict())
        return token

    def verify_token(self, token: str) -> JWTClaims:
        try:
            payload = jwt.decode(token, self.secret_key, algorithms=[self.algorithm])
            return JWTClaims(**payload)
        except JWTError:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Could not validate credentials"
            )

    async def register_hospital(self, request: HospitalRegistrationRequest) -> TokenResponse:
        # Check if hospital already exists
        existing_hospital = self.db.hospitals.find_one({
            "$or": [
                {"email": request.email},
                {"hospital_unique_identity": request.hospital_unique_identity}
            ]
        })

        if existing_hospital:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Hospital with this email or identity already exists"
            )

        # Create hospital
        hospital_id = generate_unique_id("hospital")
        print(request)
        hospital = Hospital(
            id=hospital_id,
            hospital_name=request.hospital_name,
            hospital_unique_identity=request.hospital_unique_identity,
            email=request.email,
            password_hash=self.hash_password(request.password),
            phone=request.phone,
            website_link=request.website_link,
            plan=request.plan,
            status=HospitalStatus.ACTIVE,
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow()
        )

        self.db.hospitals.insert_one(hospital.dict())

        # Create admin user
        admin_user_id = generate_unique_id("user")
        admin_user = User(
            id=admin_user_id,
            email=request.email,
            password_hash=hospital.password_hash,
            name=request.admin_name,
            role=UserRole.HOSPITAL_ADMIN,
            hospital_id=hospital_id,
            department="Administration",
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow()
        )

        self.db.users.insert_one(admin_user.dict())

        # Generate tokens
        access_token = self.create_access_token(
            admin_user_id, hospital_id, UserRole.HOSPITAL_ADMIN,
            request.email, request.plan, request.hospital_unique_identity
        )
        refresh_token = self.create_refresh_token(admin_user_id, hospital_id)

        return TokenResponse(
            access_token=access_token,
            refresh_token=refresh_token,
            expires_in=self.access_token_expire_minutes * 60
        )

    async def login(self, request: LoginRequest) -> TokenResponse:
        # Find user
        user = self.db.users.find_one({"email": request.email})
        if not user or not self.verify_password(request.password, user["password_hash"]):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Incorrect email or password"
            )

        if not user["is_active"]:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Account is deactivated"
            )

        # Get hospital info
        hospital = self.db.hospitals.find_one({"id": user["hospital_id"]})
        if not hospital or hospital["status"] != HospitalStatus.ACTIVE.value:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Hospital account is not active"
            )

        # Update last login
        self.db.users.update_one(
            {"id": user["id"]},
            {"$set": {"last_login": datetime.utcnow()}}
        )

        # Generate tokens
        access_token = self.create_access_token(
            user["id"], user["hospital_id"], UserRole(user["role"]),
            user["email"], PlanType(hospital["plan"]), hospital["hospital_unique_identity"]
        )
        refresh_token = self.create_refresh_token(user["id"], user["hospital_id"])

        return TokenResponse(
            access_token=access_token,
            refresh_token=refresh_token,
            expires_in=self.access_token_expire_minutes * 60
        )

    async def update_password(self, user_id: str, request: PasswordUpdateRequest) -> Dict[str, str]:
        user = self.db.users.find_one({"id": user_id})
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User not found"
            )

        if not self.verify_password(request.current_password, user["password_hash"]):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Current password is incorrect"
            )

        new_password_hash = self.hash_password(request.new_password)
        self.db.users.update_one(
            {"id": user_id},
            {"$set": {"password_hash": new_password_hash, "updated_at": datetime.utcnow()}}
        )

        # If this is a hospital admin, also update hospital password
        if user["role"] == UserRole.HOSPITAL_ADMIN.value:
            self.db.hospitals.update_one(
                {"id": user["hospital_id"]},
                {"$set": {"password_hash": new_password_hash, "updated_at": datetime.utcnow()}}
            )

        return {"message": "Password updated successfully"}

    async def create_user(self, hospital_id: str, request: UserCreationRequest) -> UserResponse:
        # Check if user already exists
        existing_user = self.db.users.find_one({"email": request.email})
        if existing_user:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="User with this email already exists"
            )

        # Verify hospital exists and is active
        hospital = self.db.hospitals.find_one({"id": hospital_id})
        if not hospital or hospital["status"] != HospitalStatus.ACTIVE.value:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid or inactive hospital"
            )

        # Create user
        user_id = generate_unique_id("user")
        user = User(
            id=user_id,
            email=request.email,
            password_hash=self.hash_password(request.password),
            name=request.name,
            role=request.role,
            hospital_id=hospital_id,
            department=request.department,
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow()
        )

        self.db.users.insert_one(user.dict())

        return UserResponse(
            id=user.id,
            email=user.email,
            name=user.name,
            role=user.role,
            hospital_id=user.hospital_id,
            department=user.department,
            is_active=user.is_active,
            created_at=user.created_at
        )

    def has_permission(self, user_role: UserRole, resource: str, action: str) -> bool:
        permissions = self.role_permissions.get(user_role, [])

        for permission in permissions:
            if (permission.resource == "*" and permission.action == "*") or \
               (permission.resource == resource and permission.action == "*") or \
               (permission.resource == resource and permission.action == action) or \
               (permission.resource == "*" and permission.action == action):
                return True

        return False

    async def get_current_user(self, credentials: HTTPAuthorizationCredentials = Depends(security)) -> JWTClaims:
        return self.verify_token(credentials.credentials)
