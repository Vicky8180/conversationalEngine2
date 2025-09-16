
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import Dict, List, Optional, Any
import logging

from specialists.followUp.agent import generate_followup_questions

logging.basicConfig(level=logging.INFO)
_logger = logging.getLogger(__name__)

app = FastAPI(title="Follow-up Specialist Agent")

# Modified request model to match your existing payload
class FollowupRequest(BaseModel):
    text: str
    conversation_id: str
    checkpoint: Optional[str] = None
    context: List[Dict[str, str]] = []

class FollowupResponse(BaseModel):
    dummy_response: Dict[str, Any]

@app.post("/process", response_model=FollowupResponse)
async def process_endpoint(request: dict):
    """Generate follow-up questions based on missing information"""
    try:
        _logger.info(f"Evaluating need for follow-up questions for checkpoint: {request.get('checkpoint')}")

        # Extract fields from the request dictionary, with defaults for missing fields
        text = request.get('text', '')
        checkpoint = request.get('checkpoint')
        context = request.get('context', [])

        # Call the agent function to get results
        result = await generate_followup_questions(
            text,
            checkpoint,
            context
        )

        # Log information based on what's actually in the result
        _logger.info(f"Generated followup questions result: {result}")

        # Simply return the result we got from the agent function
        # This ensures we're not assuming any particular fields
        return result
    except Exception as e:
        _logger.exception("Follow-up agent error")
        raise HTTPException(status_code=500, detail=f"Follow-up agent error: {str(e)}")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8004)  # Using port 8004 for follow-up agent
