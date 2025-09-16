
import logging
from typing import Dict, List, Optional, Any
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
import uvicorn
import time
from common.models import Checkpoint

from specialists.primary.agent import process_message

# Configure logging
logging.basicConfig(level=logging.INFO,
                   format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
_logger = logging.getLogger(__name__)

app = FastAPI(title="Primary Medical Agent")

class PrimaryRequest(BaseModel):
    text: str
    conversation_id: str
    task_id: Optional[str] = None
    checkpoint: Optional[Checkpoint] = None
    context: Optional[List[Dict[str, str]]] = Field(default_factory=list)
    checkpoint_status: Optional[str] = "pending"
    sync_agent_results: Optional[List[dict]] = Field(default_factory=dict)
    async_agent_results: Optional[Dict[str, Any]] = Field(default_factory=dict)
    task_stack: Optional[List[Dict[str, Any]]] = Field(default_factory=list)

class PrimaryResponse(BaseModel):
    response: str
    conversation_id: str
    checkpoint_status: str  # pending, in_progress, complete
    requires_human: bool = False
    processing_time: float = 0.0
    collected_inputs: Optional[Dict[str, str]] = Field(default_factory=dict)
    action_required: bool = False

@app.post("/process", response_model=PrimaryResponse)
async def process_endpoint(request: PrimaryRequest):
    """Process a patient message and generate a response"""
    start_time = time.time()

    try:
        _logger.info(f"Processing message for conversation {request.conversation_id}")

        # Process the message
        print(request.sync_agent_results, "here121")
        print(request.checkpoint, "checkpoint-=-=-=-=-=-=-=Anoop")
        result = await process_message(
            text=request.text,
            conversation_id=request.conversation_id,
            task_id=request.task_id,
            checkpoint=request.checkpoint,
            context=request.context,
            checkpoint_status=request.checkpoint_status,
            sync_agent_results=request.sync_agent_results,
            async_agent_results=request.async_agent_results,
            task_stack=request.task_stack
        )


        # Calculate processing time
        processing_time = round((time.time() - start_time) * 1000, 2)  # ms

        # Log completion
        _logger.info(f"Processed message in {processing_time}ms")

        # Return the response
        return PrimaryResponse(
            response=result["response"],
            conversation_id=request.conversation_id,
            checkpoint_status=result.get("checkpoint_status", request.checkpoint_status),
            requires_human=result.get("requires_human", False),
            processing_time=processing_time,
            collected_inputs=result.get("collected_inputs", {}),
            action_required=result.get("action_required", False)
        )

    except Exception as e:
        _logger.exception("Error processing message")
        raise HTTPException(status_code=500, detail=f"Processing error: {str(e)}")

if __name__ == "__main__":
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=8004,
        log_level="info"
    )
