



# # File: api_gateway/main.py

# import logging
# import uuid
# from typing import Dict, List, Optional

# from fastapi import FastAPI, HTTPException
# from fastapi.middleware.cors import CORSMiddleware
# from pydantic import BaseModel
# import httpx

# # ── Configuration ──────────────────────────────────────────────────────────────

# CLASSIFIER_URL    = "http://localhost:8001/classify"
# ORCHESTRATOR_URL  = "http://localhost:8002/orchestrate"
# MEMORY_BASE_URL   = "http://localhost:8010"

# # default connect+read timeout for classification and memory calls
# DEFAULT_TIMEOUT   = httpx.Timeout(10.0, read=10.0)
# # extended timeout for orchestrator call
# ORCH_TIMEOUT      = httpx.Timeout(60.0, read=60.0)

# # ── Logging ────────────────────────────────────────────────────────────────────

# logging.basicConfig(level=logging.INFO)
# _logger = logging.getLogger("api_gateway")

# # ── FastAPI Setup ─────────────────────────────────────────────────────────────

# app = FastAPI(title="Medical AI Gateway")

# app.add_middleware(
#     CORSMiddleware,
#     allow_origins=["*"],
#     allow_credentials=True,
#     allow_methods=["*"],
#     allow_headers=["*"],
# )

# # ── Models ─────────────────────────────────────────────────────────────────────

# class PatientQuery(BaseModel):
#     text: str
#     patient_id: Optional[str] = None
#     conversation_id: Optional[str] = None

# class AIResponse(BaseModel):
#     response: str
#     conversation_id: str
#     checkpoints: Optional[List[str]] = None
#     checkpoint_progress: Optional[Dict[str, bool]] = None
#     requires_human: bool = False

# # ── Routes ─────────────────────────────────────────────────────────────────────

# @app.post("/chat", response_model=AIResponse)
# async def chat_endpoint(query: PatientQuery):
#     conversation_id = query.conversation_id or str(uuid.uuid4())

#     async with httpx.AsyncClient() as client:
#         _logger.info("Calling classification service")
#         try:
#             cls_resp = await client.post(
#                 CLASSIFIER_URL,
#                 json={"text": query.text},
#                 timeout=DEFAULT_TIMEOUT
#                 )
#             cls_resp.raise_for_status()

#         # Get the full response JSON
#             response_data = cls_resp.json()

#         # Extract is_medical value directly
#             is_medical = response_data.get("is_medical", False)

#         # If not a medical conversation, return error response
#             if not is_medical:
#                 return AIResponse(
#                     response="Sorry, I am trained only for medical conversations.",
#                     conversation_id=conversation_id,
#                     requires_human=False
#                     )

#         except Exception as e:
#             _logger.exception("Classifier error")
#             raise HTTPException(status_code=502, detail=f"Classification service error: {e}")

#         # Step 2: Orchestration
#         _logger.info("Calling orchestrator service")
#         try:
#             orch_resp = await client.post(
#                 ORCHESTRATOR_URL,
#                 json={
#                     "text": query.text,
#                     "patient_id": query.patient_id,
#                     "conversation_id": conversation_id
#                 },
#                 timeout=ORCH_TIMEOUT
#             )
#             orch_resp.raise_for_status()
#             result = orch_resp.json()
#         except httpx.ReadTimeout:
#             _logger.exception("Orchestrator read timeout")
#             raise HTTPException(status_code=504, detail="Orchestrator timed out")
#         except Exception as e:
#             _logger.exception("Orchestrator error")
#             raise HTTPException(status_code=502, detail=f"Orchestration service error: {e}")

#     # Step 3: Unpack and return
#     try:
#         return AIResponse(**result)
#     except Exception as e:
#         _logger.exception("Malformed orchestrator response")
#         raise HTTPException(status_code=502, detail=f"Invalid response from orchestrator: {e}")

# @app.get("/patient/{patient_id}/conversations")
# async def get_patient_conversations(patient_id: str):
#     url = f"{MEMORY_BASE_URL}/patient/{patient_id}/conversations"
#     async with httpx.AsyncClient(timeout=DEFAULT_TIMEOUT) as client:
#         try:
#             resp = await client.get(url)
#             resp.raise_for_status()
#             return resp.json()
#         except Exception as e:
#             _logger.exception("Memory service error on get_patient_conversations")
#             raise HTTPException(status_code=502, detail=f"Memory service error: {e}")

# @app.get("/conversation/{conversation_id}")
# async def get_conversation(conversation_id: str):
#     url = f"{MEMORY_BASE_URL}/conversation/{conversation_id}"
#     async with httpx.AsyncClient(timeout=DEFAULT_TIMEOUT) as client:
#         try:
#             resp = await client.get(url)
#             resp.raise_for_status()
#             return resp.json()
#         except Exception as e:
#             _logger.exception("Memory service error on get_conversation")
#             raise HTTPException(status_code=502, detail=f"Memory service error: {e}")

# # ── Run ────────────────────────────────────────────────────────────────────────

# if __name__ == "__main__":
#     import uvicorn
#     uvicorn.run("api_gateway.main:app", host="0.0.0.0", port=8000, reload=True)






# api_gateway/main.py
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from .src.auth.routes import router as auth_router
from .routes.gateway_routes import router as gateway_router
from .middlewares.auth_middleware import AuthMiddleware
from .api.external_apis import router as external_apis_router
from .src.billing.routes import router as billing_router

app = FastAPI(
    title="Healthcare Platform API Gateway",
    description="Authentication and routing gateway for healthcare microservices",
    version="1.0.0"
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure appropriately for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Authentication middleware
app.add_middleware(AuthMiddleware)

# Include routers
app.include_router(auth_router)
app.include_router(billing_router)
app.include_router(gateway_router)
app.include_router(external_apis_router)

@app.get("/health")
async def health_check():
    return {"status": "healthy", "service": "api_gateway"}

@app.get("/")
async def root():
    return {"message": "Healthcare Platform API Gateway", "version": "1.0.0"}
