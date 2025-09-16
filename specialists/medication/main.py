# File: specialists/medication/main.py
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import Dict, List, Optional, Any
from common.models import Checkpoint, AgentResult
from .agent import process_message
import logging
app = FastAPI(title="Medication Specialist Agent")
_logger = logging.getLogger(__name__)

class MedicationRequest(BaseModel):
    text: str
    conversation_id: str
    checkpoint: Optional[Checkpoint] = None
    context: List[Dict[str, str]] = []

@app.post("/process", response_model=AgentResult)
async def process_endpoint(request: MedicationRequest):
    """Process patient message with medication specialist"""
    try:
        _logger.info(f"Received request: conversation_id={request.conversation_id}")

        result = await process_message(
            request.text,
            request.checkpoint,
            request.context
        )

        _logger.info(f"Successfully processed request: {request.conversation_id}")
        return result
    except Exception as e:
        _logger.error(f"Error processing request: {str(e)}", exc_info=True)
        return AgentResult(
            agent_name="MedicationSpecialist",
            status="error",
            result_payload={
                "error": str(e)
            },
            message_to_user=f"Medication agent error: {str(e)}",
            action_required=True
        )

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8004)
