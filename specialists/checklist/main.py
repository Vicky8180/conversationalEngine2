# File: specialists/checklist/main.py

from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel
from typing import Dict, List, Optional, Any, Union, Literal
import logging
import json
from datetime import datetime

from specialists.checklist.agent import track_checkpoint_progress
from common.models import CheckpointType, CheckpointStatus, AgentResponseStatus, Checkpoint

logging.basicConfig(level=logging.INFO)
_logger = logging.getLogger(__name__)

app = FastAPI(title="Checklist Specialist Agent")

class ChecklistRequest(BaseModel):
    text: str
    conversation_id: str
    checkpoint: Optional[Checkpoint] = None
    context: Optional[Union[List[Dict[str, str]], Dict[str, Any]]] = []

class ChecklistResponse(BaseModel):
    checkpoint_complete: bool
    progress_percentage: float
    next_question: Optional[str] = None
    confidence: Optional[float] = None


@app.post("/process", response_model=ChecklistResponse)
async def process_endpoint(request: ChecklistRequest):
    """Track checkpoint progress in the conversation"""
    try:

        if request.checkpoint:

            _logger.info(f"Evaluating checkpoint: {request.checkpoint.name}")
        else:
            _logger.info("No active checkpoint provided")

        # Handle different context formats

        context_list = []
        if isinstance(request.context, list):
            context_list = request.context
        elif isinstance(request.context, dict):
            # Convert dictionary to list if needed
            context_list = [request.context]
        else:
            _logger.warning(f"Unexpected context type: {type(request.context)}")
            context_list = []

        _logger.info(f"Context type: {type(request.context)}, processed to list with {len(context_list)} items")


        result = await track_checkpoint_progress(
            request.text,
            request.checkpoint,
            context_list
        )


        _logger.info(f"Checkpoint evaluation: complete={result['checkpoint_complete']}, "
                    f"confidence={result.get('confidence', 0):.2f}, "
                    f"questions_asked={result.get('checkpoint_questions_count', 0)}")

        if result.get('reasoning'):
            _logger.info(f"Reasoning: {result['reasoning']}")

        if result.get('next_question') and not result['checkpoint_complete']:
            _logger.info(f"Suggested next question: {result['next_question']}")

        return ChecklistResponse(**result)
    except Exception as e:
        _logger.exception("Checklist agent error")
        raise HTTPException(status_code=500, detail=f"Checklist agent error: {str(e)}")

@app.post("/debug")
async def debug_endpoint(request: Request):
    """Debug endpoint to inspect incoming request bodies"""
    body = await request.body()
    try:
        data = json.loads(body)
        _logger.info(f"Debug - Request body: {data}")
        _logger.info(f"Debug - Context type: {type(data.get('context'))}")
        return {"status": "debug complete", "body": data}
    except Exception as e:
        _logger.exception("Debug error")
        return {"status": "error", "message": str(e), "raw_body": body.decode('utf-8', errors='replace')}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8004)
