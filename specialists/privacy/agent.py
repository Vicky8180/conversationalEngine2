

# File: specialists/privacy/agent.py
from typing import Dict, List, Optional, Any
import re
from datetime import datetime
from common.gemini_client import get_gemini_client
from common.models import AgentResult, AgentResponseStatus
from specialists.privacy.controller import verify_user_exists
import logging
from common.gemini_client import get_gemini_client

# Configure logging
logger = logging.getLogger(__name__)

async def process_message(fullname: str, dob: str, number: str, checkpoint: Optional[str] = None, context: Optional[List[Dict[str, str]]] = None) -> AgentResult:
    """
    Process message and verify user using controller logic

    Args:
        fullname: User's full name
        dob: User's date of birth
        number: User's phone/identification number
        checkpoint: Optional checkpoint parameter
        context: Optional context parameter

    Returns:
        AgentResult with verification status
    """
    try:

        logger.info(f"Processing message for user verification: {fullname}")

        # Use controller logic to verify user
        verification_result = await verify_user_exists(fullname, dob, number)

        if verification_result["exists"]:
            return AgentResult(
                agent_name="PrivacySupportAgent",
                status="success",
                result_payload={
                    "user_verification": {
                        "user_exists": True,
                        "user_id": verification_result["user_id"],
                        "user_data": verification_result["user_data"]
                    }
                },
                message_to_user=f"User {fullname} has been successfully verified and found in our database.",
                action_required=False
            )
        else:
            return AgentResult(
                agent_name="PrivacySupportAgent",
                status="error",
                result_payload={
                    "user_verification": {
                        "user_exists": False,
                        "user_id": None,
                        "user_data": None
                    }
                },
                message_to_user=f"User {fullname} could not be found in our database. Please verify your details.",
                action_required=True
            )

    except Exception as e:
        logger.error(f"Error during user verification processing: {e}")
        return AgentResult(
            agent_name="PrivacySupportAgent",
            status="error",
            result_payload={
                "error": str(e),
                "user_verification": {
                    "user_exists": False,
                    "user_id": None,
                    "user_data": None
                }
            },
            message_to_user=f"An error occurred during verification: {str(e)}",
            action_required=True
        )


