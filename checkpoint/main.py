# File: checkpoint/main.py
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime

from checkpoint.generator import generate_checkpoints
from common.models import Task, Checkpoint, CheckpointType

app = FastAPI(title="Checkpoint Generator Service")

class CheckpointRequest(BaseModel):
    text: str
    conversation_id: str
    task_type: CheckpointType = "Main"

class CheckpointResponse(BaseModel):
    task: Task
    checkpoints: List[Checkpoint]
    timestamp: datetime = datetime.now()

@app.post("/generate", response_model=CheckpointResponse)
async def generate_endpoint(request: CheckpointRequest):
    """Generate medical conversation checkpoints based on initial query"""
    try:

        checkpoints_data = await generate_checkpoints(request.text, request.task_type)


        # Create checkpoint objects
        checkpoint_objects = []

        for i, checkpoint_info in enumerate(checkpoints_data):

            checkpoint = Checkpoint(
                name=checkpoint_info.get("text"),  # Changed 'id' to 'name'
                status="pending",
                expected_inputs=checkpoint_info.get("expected_inputs", []),
                collected_inputs=[]  # Added missing field
            )

            checkpoint_objects.append(checkpoint)


        # Create task object


        task = Task(
            task_id=f"task_{request.conversation_id}_{datetime.now().strftime('%Y%m%d%H%M%S')}",
            label=f"Task generated from: {request.text}",
            source=request.task_type,
            checklist=checkpoint_objects,
            current_checkpoint_index=0,
            is_active=True
        )


        return CheckpointResponse(
            task=task,
            checkpoints=checkpoint_objects
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Checkpoint generation error: {str(e)}")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8003)
