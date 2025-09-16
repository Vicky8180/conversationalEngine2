#specialists/human_intervention/main.py
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import Dict, List, Optional, Any
from common.models import AgentResult, AgentResponseStatus, Checkpoint
from datetime import datetime
from specialists.human_intervention.agent import process_message
import logging
import traceback

# Configure logging
logging.basicConfig(level=logging.INFO,
                    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

app = FastAPI(title="Human Intervention Specialist")

class InterventionRequest(BaseModel):
    text: str
    conversation_id: str
    checkpoint: Optional[Checkpoint] = None
    context: List[Dict[str, str]] = []

class InterventionResponse(BaseModel):
    result: AgentResult

@app.post("/process", response_model=InterventionResponse)
async def process_endpoint(request: InterventionRequest):
    """
    Robust endpoint for processing intervention requests

    Args:
        request: Intervention request with message details

    Returns:
        Structured intervention response
    """
    try:
        # Log incoming request details
        logger.info(f"Processing request for conversation: {request.conversation_id}")
        logger.info(f"Message length: {len(request.text)}")
        logger.info(f"Context entries: {len(request.context)}")

        # Process message with comprehensive error handling
        result = await process_message(
            request.text,
            request.context
        )

        # Log result details
        logger.info(f"Intervention result - Requires human: {result.result_payload.get('requires_human', False)}")
        logger.info(f"Severity: {result.result_payload.get('severity', 'unknown')}")

        return InterventionResponse(result=result)

    except Exception as e:
        # Comprehensive error logging
        logger.error(f"Endpoint processing error: {e}")
        logger.error(traceback.format_exc())

        # Create a fallback AgentResult for critical failures
        fallback_result = AgentResult(
            agent_name="InterventionChecker",
            status="error",
            result_payload={
                "requires_human": True,
                "reason": f"Critical endpoint error: {str(e)}",
                "severity": "high",
                "error_details": traceback.format_exc()
            },
            message_to_user="Critical system error. Immediate human review required.",
            action_required=True,
            timestamp=datetime.now(),
            consumed=False
        )

        # Return structured response even in error case
        return InterventionResponse(result=fallback_result)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8004)
