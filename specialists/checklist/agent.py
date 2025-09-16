

from typing import Dict, List, Optional, Any
from common.gemini_client import get_gemini_client
from common.models import Checkpoint
import logging
from orchestrator.timing import TimingMetrics

_logger = logging.getLogger(__name__)

async def track_checkpoint_progress(text: str, checkpoint: Optional[Checkpoint], context: List[Dict[str, str]]) -> Dict[str, Any]:
    """
    Simplified checkpoint progress tracker that returns only essential fields,
    now with a softer evaluation to lower strictness.

    Args:
        text: Patient's message
        checkpoint: Current conversation checkpoint object
        context: Previous conversation context

    Returns:
        Dict with simplified checkpoint tracking assessment including timing metrics
    """
    # If no checkpoint is active, all are complete
    timing = TimingMetrics()
    timing.start("total_processing")

    if not checkpoint:
        timing.end("total_processing")
        return {
            "checkpoint_complete": True,
            "progress_percentage": 100.0,
            "next_checkpoint": None,
            "confidence": 1.0,
            "timing_metrics": timing.get_metrics()
        }

    # Format context for the model
    timing.start("context_formatting")
    context_str = ""
    if context:
        for turn in context:
            try:
                if turn.get("role") == "user":
                    context_str += f"Patient: {turn.get('content', '')}\n"
                else:
                    context_str += f"Assistant: {turn.get('content', '')}\n"
            except (AttributeError, TypeError) as e:
                _logger.warning(f"Error processing context item: {e}")
                continue
    timing.end("context_formatting")

    client = get_gemini_client()

    # Create a simplified and forgiving prompt
    timing.start("prompt_creation")
    prompt = f"""
    You are evaluating if a patient has provided sufficient information for the current checkpoint question.
    Be forgiving and lenient in your judgment. If the message even partially covers the expectation, you can say 'Yes'.

    CURRENT CHECKPOINT QUESTION: {checkpoint.name}
    EXPECTED INPUTS: {', '.join(checkpoint.expected_inputs) if checkpoint.expected_inputs else 'Not specified'}

    CONVERSATION HISTORY:
    {context_str}

    PATIENT'S MOST RECENT MESSAGE: "{text}"

    RESPOND WITH:
    Complete: [Yes/No]
    Confidence: [0-100]
    """
    timing.end("prompt_creation")

    try:
        timing.start("checkpoint_llm_call")  # Fixed typo
        response = await client.generate_content(prompt)
        timing.end("checkpoint_llm_call")
        response_text = response.text.strip()
    except Exception as e:
        timing.end("checkpoint_llm_call")  # End timing even on error
        timing.end("total_processing")
        _logger.exception("Error calling Gemini API")
        return {
            "checkpoint_complete": False,
            "progress_percentage": 0.0,
            "next_checkpoint": None,
            "confidence": 0.0,
            "timing_metrics": timing.get_metrics()
        }

    # Parse response (simplified)
    timing.start("response_parsing")
    checkpoint_complete = False
    confidence = 0.0

    for line in response_text.split('\n'):
        if line.startswith("Complete:"):
            checkpoint_complete = "yes" in line.lower()
        elif line.startswith("Confidence:"):
            try:
                confidence_text = line[11:].strip().replace('%', '')
                confidence = float(confidence_text) / 100.0
            except ValueError:
                confidence = 0.5  # Default if parsing fails
    timing.end("response_parsing")

    # Softer evaluation logic
    timing.start("evaluation_logic")
    LOW_CONFIDENCE_THRESHOLD = 0.6  # Reduced threshold

    if checkpoint_complete and confidence >= LOW_CONFIDENCE_THRESHOLD:
        final_checkpoint_complete = True
        progress_percentage = 100.0
    else:
        # Apply a soft boost to the progress even at lower confidence
        progress_percentage = min(95.0, (confidence + 0.15) * 100)
        final_checkpoint_complete = False
    timing.end("evaluation_logic")

    timing.end("total_processing")

    # Get timing metrics
    metrics = timing.get_metrics()

    # Print detailed timing information with percentages
    total_time = metrics.get('total_processing', 0)
    print("\n" + "="*60)
    print("CHECKPOINT PROGRESS TIMING BREAKDOWN")
    print("="*60)
    for step, duration in metrics.items():
        if step != 'total_processing':
            percentage = (duration / total_time * 100) if total_time > 0 else 0
            print(f"{step.replace('_', ' ').title():<25}: {duration:>8.2f}ms ({percentage:>5.1f}%)")
    print("-" * 60)
    print(f"{'TOTAL':<25}: {total_time:>8.2f}ms (100.0%)")
    print("="*60)

    # Highlight the LLM call specifically
    llm_time = metrics.get('checkpoint_llm_call', 0)
    print(f"🚀 LLM Call Duration: {llm_time:.2f}ms")

    # Also log for monitoring
    _logger.info(f"Checkpoint progress timing: {metrics}")

    # Return only the requested fields plus timing metrics
    return {
        "checkpoint_complete": final_checkpoint_complete,
        "progress_percentage": progress_percentage,
        "next_checkpoint": None,
        "confidence": confidence,
        "timing_metrics": metrics
    }
