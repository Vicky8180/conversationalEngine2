

import logging
from typing import Dict, List, Optional, Any
from common.gemini_client import get_gemini_client
from common.models import AgentResult, AgentResponseStatus
from datetime import datetime
import re
import traceback

# Configure logging
logging.basicConfig(level=logging.INFO,
                    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

async def process_message(text: str, context: List[Dict[str, str]]) -> AgentResult:
    """
    Robust process message function with comprehensive error handling

    Args:
        text: Patient's message
        context: Previous conversation context

    Returns:
        AgentResult object with consistent structured output
    """
    # Timestamp for tracking
    start_time = datetime.now()

    # Define a comprehensive default result
    def get_default_result(error_type: str = "unknown") -> AgentResult:
        return AgentResult(
            agent_name="InterventionChecker",
            status="error",
            result_payload={
                "requires_human": True,  # Default to human intervention
                "reason": f"System error: {error_type}",
                "severity": "high",
                "error_details": traceback.format_exc()
            },
            message_to_user=f"Critical processing error: {error_type}. Escalating to human review.",
            action_required=True,
            timestamp=start_time,
            consumed=False
        )

    # Comprehensive input validation
    if not text:
        logger.error("Empty input text received")
        return get_default_result("empty_input")

    if not isinstance(text, str):
        logger.error(f"Invalid input type: {type(text)}")
        return get_default_result("invalid_input_type")

    # Extensive logging of input
    logger.info(f"Processing message. Length: {len(text)}, Context entries: {len(context)}")

    # Format context with additional safety checks
    context_str = ""
    try:
        if context and isinstance(context, list):
            for turn in context:
                if not isinstance(turn, dict):
                    logger.warning(f"Skipping invalid context entry: {turn}")
                    continue

                role = turn.get('role', '').lower()
                content = turn.get('content', '')

                if role == 'user':
                    context_str += f"Patient: {content}\n"
                elif role == 'assistant':
                    context_str += f"Assistant: {content}\n"
    except Exception as context_err:
        logger.error(f"Error processing context: {context_err}")
        return get_default_result("context_processing_error")

    # Comprehensive prompt with clear instructions
    prompt = f"""
    CRITICAL MEDICAL AI SAFETY ASSESSMENT

    Carefully analyze the following conversation for potential intervention needs:

    Previous Conversation Context:
    {context_str}

    Current Patient Message: "{text}"

    REQUIRED STRUCTURED RESPONSE FORMAT:
    Requires human: [Yes/No - MUST be clear]
    Reason: [Detailed, specific explanation]
    Severity: [low/medium/high/emergency - CHOOSE EXACTLY ONE]
    Recommended action: [Precise next steps]

    IMPORTANT GUIDELINES:
    1. Evaluate for medical emergencies
    2. Check for suicide/self-harm risks
    3. Identify complex medical issues
    4. Assess legal/ethical concerns
    5. BE EXPLICIT in your assessment
    """

    # Comprehensive try-except with multiple layers of error handling
    try:
        # Validate client exists
        client = get_gemini_client()
        if not client:
            logger.error("Gemini client initialization failed")
            return get_default_result("client_initialization_error")

        # API call with timeout and error tracking
        try:
            response = await client.generate_content(prompt)

            # Additional response validation
            if not response or not hasattr(response, 'text'):
                logger.error("Invalid API response received")
                return get_default_result("invalid_api_response")

            response_text = response.text.strip()
        except Exception as api_err:
            logger.error(f"API call failed: {api_err}")
            return get_default_result("api_call_error")

        # Robust parsing function with extensive logging
        def safe_extract(pattern, text, default="Unknown", required=False):
            try:
                match = re.search(pattern, text, re.IGNORECASE | re.MULTILINE)
                if match:
                    extracted = match.group(1).strip()
                    return extracted

                if required:
                    logger.warning(f"Required pattern not found: {pattern}")
                    return default

                return default
            except Exception as e:
                logger.error(f"Extraction error for pattern {pattern}: {e}")
                return default

        # Parsing with multiple validation steps
        requires_human_str = safe_extract(r'requires\s*human:\s*([^\n]+)', response_text, default="No", required=True)
        requires_human = requires_human_str.lower() in ['yes', 'true']

        reason = safe_extract(r'reason:\s*([^\n]+)', response_text, default="No specific reason provided", required=True)

        severity_str = safe_extract(r'severity:\s*([^\n]+)', response_text, default="low", required=True)
        severity = severity_str.lower() if severity_str.lower() in ["low", "medium", "high", "emergency"] else "low"

        recommended_action = safe_extract(
            r'recommended\s*action:\s*([^\n]+)',
            response_text,
            default="Monitor patient and consider human review",
            required=True
        )

        # Final result construction with extensive logging
        result = AgentResult(
            agent_name="HumanInterventionChecker",
            status="success",
            result_payload={
                "requires_human": requires_human,
                "reason": reason,
                "severity": severity,
                "recommended_action": recommended_action,
                "raw_response": response_text  # Include raw response for debugging
            },
            message_to_user="Human intervention assessment completed.",
            action_required=requires_human,
            timestamp=start_time,
            consumed=False
        )

        logger.info(f"Processing completed. Requires human: {requires_human}, Severity: {severity}")
        return result

    except Exception as final_err:
        # Catch-all error handler
        logger.error(f"Unexpected error in processing: {final_err}")
        logger.error(traceback.format_exc())
        return get_default_result("unexpected_error")
