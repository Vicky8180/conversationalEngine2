# File: summary/main.py
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import Dict, List, Optional, Any

from summary.generator import generate_summary

app = FastAPI(title="Summary Generator Service")

class SummaryRequest(BaseModel):
    conversation_id: str
    patient_id: Optional[str] = None
    context: List[Dict[str, str]]

class SummaryResponse(BaseModel):
    summary: str
    tags: List[str]
    key_points: List[str]

@app.post("/generate", response_model=SummaryResponse)
async def generate_endpoint(request: SummaryRequest):
    """Generate a summary for a medical conversation"""
    try:
        result = await generate_summary(
            request.context,
            request.conversation_id,
            request.patient_id
        )
        return SummaryResponse(**result)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Summary generation error: {str(e)}")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8006)
