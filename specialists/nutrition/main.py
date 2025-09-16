

# File: specialists/nutrition/main.py
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import Dict, List, Optional, Any
from common.models import Checkpoint, AgentResult
from specialists.nutrition.agent import process_message

app = FastAPI(title="Nutrition Specialist Agent")

class NutritionRequest(BaseModel):
    text: str
    conversation_id: str
    checkpoint: Optional[Checkpoint] = None
    context: List[Dict[str, str]] = []

@app.post("/process", response_model=AgentResult)
async def process_endpoint(request: NutritionRequest):
    """Process patient message with nutrition specialist"""
    try:
        result = await process_message(
            request.text,
            request.checkpoint,
            request.context
        )
        return result
    except Exception as e:
        return AgentResult(
            agent_name="NutritionSpecialist",
            status="error",
            result_payload={
                "error": str(e)
            },
            message_to_user=f"Nutrition agent error: {str(e)}",
            action_required=True
        )

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8004)
