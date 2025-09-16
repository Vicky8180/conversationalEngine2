# api_gateway/middleware/auth_middleware.py
from fastapi import Request, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse
from ..src.auth.controller import AuthController
from ..src.auth.schema import JWTClaims, UserRole
import json

class AuthMiddleware(BaseHTTPMiddleware):
    def __init__(self, app):
        super().__init__(app)
        self.auth_controller = AuthController()
        self.security = HTTPBearer()

        # Routes that don't require authentication
        self.public_routes = {
            "/auth/hospital/register",
            "/auth/login",
            "/docs",
            "/redoc",
            "/openapi.json",
            "/health"
        }

        # Resource to service mapping
        self.service_routes = {
            "/orchestrator": "orchestrator",
            "/memory": "memory",
            "/detector": "detector",
            "/checkpoint": "checkpoint",
            "/billing": "billing"
        }

    async def dispatch(self, request: Request, call_next):
        # Skip authentication for public routes
        if request.url.path in self.public_routes:
            return await call_next(request)

        # Extract authorization header
        authorization = request.headers.get("Authorization")
        if not authorization:
            return JSONResponse(
                status_code=status.HTTP_401_UNAUTHORIZED,
                content={"detail": "Authorization header missing"}
            )

        try:
            # Verify token
            token = authorization.replace("Bearer ", "")
            claims = self.auth_controller.verify_token(token)

            # Add user info to request state
            request.state.user = claims

            # Check service-specific permissions
            if not await self.check_service_permission(request, claims):
                return JSONResponse(
                    status_code=status.HTTP_403_FORBIDDEN,
                    content={"detail": "Insufficient permissions for this service"}
                )

            response = await call_next(request)
            return response

        except HTTPException as e:
            return JSONResponse(
                status_code=e.status_code,
                content={"detail": e.detail}
            )
        except Exception as e:
            return JSONResponse(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                content={"detail": "Internal server error"}
            )

    async def check_service_permission(self, request: Request, claims: JWTClaims) -> bool:
        """Check if user has permission to access specific service"""
        path = request.url.path
        method = request.method.lower()

        # Get service from path
        service = None
        for route_prefix, service_name in self.service_routes.items():
            if path.startswith(route_prefix):
                service = service_name
                break

        if not service:
            return True  # Allow if not a service-specific route

        # Check role-based permissions
        if claims.role == UserRole.ADMIN:
            return True

        # Hospital admin has access to most services
        if claims.role == UserRole.HOSPITAL_ADMIN:
            return True

        # Service-specific permission checks
        if service == "billing":
            return claims.role in [UserRole.ADMIN, UserRole.HOSPITAL_ADMIN]

        # Medical staff can access medical services
        if service in ["orchestrator", "detector", "checkpoint", "memory"]:
            return claims.role in [UserRole.HOSPITAL_ADMIN, UserRole.DOCTOR, UserRole.NURSE, UserRole.STAFF]

        return False
