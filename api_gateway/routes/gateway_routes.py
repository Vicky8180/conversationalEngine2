


from fastapi import APIRouter, Depends, Request, HTTPException
from fastapi.responses import Response
from ..middlewares.auth_middleware import AuthMiddleware
from ..src.auth.controller import AuthController
from ..src.auth.schema import JWTClaims
import httpx
import os

router = APIRouter()
auth_controller = AuthController()

# Service URLs
SERVICE_URLS = {
    "orchestrator": os.getenv("ORCHESTRATOR_URL", "http://localhost:8002"),
    "memory": os.getenv("MEMORY_URL", "http://localhost:8010"),
    "detector": os.getenv("DETECTOR_URL", "http://localhost:8014"),
    "checkpoint": os.getenv("CHECKPOINT_URL", "http://localhost:8003"),
}

# Generic proxy route
@router.api_route("/{path:path}", methods=["GET", "POST", "PUT", "DELETE", "PATCH"])
async def proxy_orchestrator(
    request: Request,
    path: str,
    current_user: JWTClaims = Depends(auth_controller.get_current_user)
):
    return await proxy_request("orchestrator", path, request, current_user)

@router.api_route("/memory/{path:path}", methods=["GET", "POST", "PUT", "DELETE", "PATCH"])
async def proxy_memory(
    request: Request,
    path: str,
    current_user: JWTClaims = Depends(auth_controller.get_current_user)
):
    return await proxy_request("memory", path, request, current_user)

@router.api_route("/detector/{path:path}", methods=["GET", "POST", "PUT", "DELETE", "PATCH"])
async def proxy_detector(
    request: Request,
    path: str,
    current_user: JWTClaims = Depends(auth_controller.get_current_user)
):
    return await proxy_request("detector", path, request, current_user)

@router.api_route("/checkpoint/{path:path}", methods=["GET", "POST", "PUT", "DELETE", "PATCH"])
async def proxy_checkpoint(
    request: Request,
    path: str,
    current_user: JWTClaims = Depends(auth_controller.get_current_user)
):
    return await proxy_request("checkpoint", path, request, current_user)

# Proxy core logic
async def proxy_request(service: str, path: str, request: Request, current_user: JWTClaims):
    service_url = SERVICE_URLS.get(service)
    if not service_url:
        raise HTTPException(status_code=404, detail="Service not found")

    target_url = f"{service_url}/{path}"
    print(f"Proxying to: {target_url}")

    # Read body and headers
    body = await request.body()
    headers = dict(request.headers)
    headers.pop("host", None)  # Remove host to avoid conflicts

    # Add user context headers
    headers["X-User-ID"] = current_user.user_id
    headers["X-Hospital-ID"] = current_user.hospital_id
    headers["X-User-Role"] = current_user.role.value
    headers["X-User-Plan"] = current_user.plan.value

    async with httpx.AsyncClient() as client:
        try:
            response = await client.request(
                method=request.method,
                url=target_url,
                headers=headers,
                content=body,
                params=request.query_params,
                timeout=30.0
            )

            return Response(
                content=response.content,
                status_code=response.status_code,
                headers={
                    key: value for key, value in response.headers.items()
                    if key.lower() in ["content-type", "content-disposition"]
                },
                media_type=response.headers.get("content-type")
            )

        except httpx.RequestError as e:
            raise HTTPException(status_code=503, detail=f"Service unavailable: {str(e)}")
