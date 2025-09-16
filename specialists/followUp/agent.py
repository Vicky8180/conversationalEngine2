from typing import Dict, List, Optional, Any
from common.gemini_client import get_gemini_client

async def generate_followup_questions(text: str, checkpoint: Optional[str], context: List[Dict[str, str]]) -> Dict[str, Any]:

    dummy_response = {
        "followup_questions": ["Question 1- Followup", "Question 2- Followup", "Question 3- Followup"],
    }


    return {
      "dummy_response": dummy_response

    }
