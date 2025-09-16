

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from common.models import Patient, AgentResult
from specialists.privacy.controller import insert_patient_data, test_connection
import logging
import traceback
from typing import Dict, List, Optional, Any
from common.models import Checkpoint, AgentResult

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="Privacy Support Agent")

class PrivacyRequest(BaseModel):
    # fullname: str
    # dob: str
    # number: str
    text: str
    conversation_id: str
    checkpoint: Optional[Checkpoint] = None
    context: List[Dict[str, str]] = []

@app.on_event("startup")
async def startup_event():
    """Test database connection on startup"""
    logger.info("Starting Privacy Specialist...")
    try:
        connection_ok = await test_connection()
        if connection_ok:
            logger.info("Privacy Specialist started successfully with database connection")
        else:
            logger.warning("Privacy Specialist started but database connection failed")
    except Exception as e:
        logger.error(f"Error during startup: {e}")
        logger.error(traceback.format_exc())

@app.get("/")
async def root():
    """Root endpoint"""
    return {"message": "Privacy Support Agent is running", "status": "active"}

@app.post("/process", response_model=AgentResult)
async def process_endpoint(request: PrivacyRequest):
    """Process user message with privacy support agent - handles user verification"""
    try:




        # Import agent's process_message function and use it for verification
        from specialists.privacy.agent import process_message

        # Call agent's process_message which uses controller logic
        result = await process_message(
            # fullname=request.fullname,
            # dob=request.dob,
            # number=request.number,
            text=request.text,
            checkpoint=request.checkpoint,
            context=request.context
        )

        return result

    except ValueError as ve:
        logger.error(f"Validation error: {ve}")
        return AgentResult(
            agent_name="PrivacySupportAgent",
            status="error",
            result_payload={"error": str(ve)},
            message_to_user=f"Validation error: {str(ve)}",
            action_required=True
        )
    except Exception as e:
        logger.error(f"Error in process_endpoint: {e}")
        logger.error(traceback.format_exc())
        return AgentResult(
            agent_name="PrivacySupportAgent",
            status="error",
            result_payload={"error": str(e)},
            message_to_user=f"Privacy agent error: {str(e)}",
            action_required=True
        )

@app.post("/patient")
async def create_patient(patient: Patient):
    """Insert patient data into MongoDB"""
    try:
        logger.info(f"Creating patient: {patient.name}")
        inserted_id = await insert_patient_data(patient)
        return {
            "status": "success",
            "inserted_id": inserted_id,
            "message": f"Patient {patient.name} created successfully"
        }
    except Exception as e:
        logger.error(f"Error creating patient: {e}")
        logger.error(traceback.format_exc())
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    import uvicorn
    logger.info("Starting Privacy Specialist on port 8004")
    uvicorn.run("specialists.privacy.main:app", host="0.0.0.0", port=8004, reload=True)
