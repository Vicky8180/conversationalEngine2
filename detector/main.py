# from fastapi import FastAPI
# from pydantic import BaseModel
# from detector import detect_agents_to_trigger

# app = FastAPI()

# class UserInput(BaseModel):
#     text: str

# @app.post("/detect-agents")
# async def detect_agents(user_input: UserInput):
#     agents = await detect_agents_to_trigger(user_input.text)
#     return {"triggered_agents": agents}



from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from typing import Optional, Dict, Any
from detector.ruleEngine import detect_agents_to_trigger, PlanType, get_detection_stats, health_check
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="AI Agent Detection API",
    description="Detect which AI agents to trigger based on user input with Lite and Pro plans",
    version="2.0.0"
)

class UserInput(BaseModel):
    text: str = Field(..., description="User's message text", min_length=1, max_length=10000)
    plan_type: Optional[str] = Field(default="lite", description="Plan type: 'lite' or 'pro'")

class DetectionResponse(BaseModel):
    triggered_agents: list[str] = Field(..., description="List of agents that should be triggered")
    plan_type: str = Field(..., description="Plan type used for detection")
    detection_time_ms: Optional[float] = Field(None, description="Time taken for detection in milliseconds")

class DetailedDetectionResponse(DetectionResponse):
    text_length: int = Field(..., description="Length of input text")
    agent_count: int = Field(..., description="Number of agents triggered")
    detection_method: str = Field(..., description="Method used for detection")
    timestamp: str = Field(..., description="Detection timestamp")

@app.get("/")
async def root():
    """Root endpoint with API information"""
    return {
        "message": "AI Agent Detection API",
        "version": "2.0.0",
        "plans": {
            "lite": "Fast rule-based detection",
            "pro": "Comprehensive rule-based + LLM detection"
        },
        "endpoints": {
            "detect_agents": "/detect-agents",
            "detect_agents_detailed": "/detect-agents/detailed",
            "health": "/health"
        }
    }

@app.post("/detect-agents", response_model=DetectionResponse)
async def detect_agents(user_input: UserInput):
    """
    Detect which agents to trigger based on user input

    - **Lite Plan**: Fast rule-based detection only
    - **Pro Plan**: Enhanced rule-based + LLM detection for maximum accuracy
    """
    try:
        # Validate plan type
        plan_type_lower = user_input.plan_type.lower()
        if plan_type_lower not in ["lite", "pro"]:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid plan_type '{user_input.plan_type}'. Must be 'lite' or 'pro'"
            )

        # Convert to enum
        plan_enum = PlanType.LITE if plan_type_lower == "lite" else PlanType.PRO

        # Detect agents
        agents = await detect_agents_to_trigger(user_input.text, plan_enum)

        logger.info(f"Detection completed - Plan: {plan_type_lower}, Agents: {agents}")

        return DetectionResponse(
            triggered_agents=agents,
            plan_type=plan_type_lower
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Detection error: {e}")
        raise HTTPException(status_code=500, detail="Internal server error during detection")

@app.post("/detect-agents/detailed", response_model=DetailedDetectionResponse)
async def detect_agents_detailed(user_input: UserInput):
    """
    Detect agents with detailed statistics and timing information

    - **Lite Plan**: Fast rule-based detection with performance metrics
    - **Pro Plan**: Enhanced detection with comprehensive analytics
    """
    try:
        # Validate plan type
        plan_type_lower = user_input.plan_type.lower()
        if plan_type_lower not in ["lite", "pro"]:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid plan_type '{user_input.plan_type}'. Must be 'lite' or 'pro'"
            )

        # Convert to enum
        plan_enum = PlanType.LITE if plan_type_lower == "lite" else PlanType.PRO

        # Get detailed detection stats
        stats = await get_detection_stats(user_input.text, plan_enum)

        logger.info(f"Detailed detection completed - Plan: {plan_type_lower}, Stats: {stats}")

        return DetailedDetectionResponse(
            triggered_agents=stats["agents"],
            plan_type=stats["plan_type"],
            detection_time_ms=stats["detection_time_ms"],
            text_length=stats["text_length"],
            agent_count=stats["agent_count"],
            detection_method=stats["detection_method"],
            timestamp=stats["timestamp"]
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Detailed detection error: {e}")
        raise HTTPException(status_code=500, detail="Internal server error during detailed detection")

@app.get("/health")
async def health():
    """
    Health check endpoint to monitor system status

    Returns system health information including:
    - Detection system status
    - LLM service availability (for Pro plan)
    - Rules loading status
    """
    try:
        health_info = await health_check()

        if health_info["status"] == "healthy":
            return health_info
        else:
            raise HTTPException(status_code=503, detail=health_info)

    except Exception as e:
        logger.error(f"Health check error: {e}")
        raise HTTPException(status_code=503, detail="Health check failed")

@app.get("/plans")
async def get_plans():
    """Get information about available plans"""
    return {
        "available_plans": [
            {
                "name": "lite",
                "description": "Fast rule-based detection",
                "features": [
                    "Rule-based pattern matching",
                    "Optimized for speed",
                    "Basic agent detection",
                    "Instant response"
                ],
                "use_cases": ["Quick interactions", "High-volume requests", "Basic detection needs"]
            },
            {
                "name": "pro",
                "description": "Comprehensive rule-based + LLM detection",
                "features": [
                    "Enhanced rule-based patterns",
                    "LLM-powered detection",
                    "Advanced prioritization",
                    "Maximum accuracy",
                    "Detailed analytics"
                ],
                "use_cases": ["Complex medical queries", "Critical decision making", "Comprehensive analysis"]
            }
        ]
    }

# Custom exception handler for better error responses
@app.exception_handler(ValueError)
async def value_error_handler(request, exc):
    return HTTPException(status_code=400, detail=str(exc))

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8014)
