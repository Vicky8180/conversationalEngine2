
# File: specialists/nutrition/agent.py
from typing import Dict, List, Optional, Any
from common.gemini_client import get_gemini_client
from common.models import AgentResult, AgentResponseStatus

async def process_message(text: str, checkpoint: Optional[str], context: List[Dict[str, str]]) -> AgentResult:
    """
    Process a patient message with the nutrition specialist agent

    Args:
        text: Patient's message
        checkpoint: Current conversation checkpoint question
        context: Previous conversation context

    Returns:
        AgentResult with structured nutrition advice and metadata
    """
    try:
        client = get_gemini_client()

        # Format context for the model
        context_str = ""
        if context:
            for turn in context:
                if turn["role"] == "user":
                    context_str += f"Patient: {turn['content']}\n"
                else:
                    context_str += f"Assistant: {turn['content']}\n"

        prompt = f"""
        You are a nutrition specialist helping with a medical conversation.

        Previous conversation:
        {context_str}

        Patient's message: "{text}"

        Please provide nutrition-related advice that would be helpful for this patient.
        Also extract any food or nutrition-related entities mentioned by the patient.

        Format your response as:
        Advice: [your nutrition advice here]
        Entities: [comma-separated list of food or nutrition entities]
        """

        response = await client.generate_content(prompt)
        response_text = response.text.strip()

        # Parse response
        advice = ""
        entities = []

        for line in response_text.split('\n'):
            if line.startswith("Advice:"):
                advice = line[7:].strip()
            elif line.startswith("Entities:"):
                entities_text = line[9:].strip()
                entities = [e.strip() for e in entities_text.split(',') if e.strip()]

        # If parsing failed, use the whole response as advice
        if not advice:
            advice = response_text

        return AgentResult(
            agent_name="NutritionSpecialist",
            status="success",
            result_payload={
                "advice": advice,
                "entities": entities
            },
            message_to_user=advice,
            action_required=False
        )

    except Exception as e:
        return AgentResult(
            agent_name="NutritionSpecialist",
            status="error",
            result_payload={
                "error": str(e)
            },
            message_to_user=f"An error occurred while processing nutrition advice: {str(e)}",
            action_required=True
        )
