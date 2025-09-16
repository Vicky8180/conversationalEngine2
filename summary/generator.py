# File: summary/generator.py
from typing import Dict, List, Optional, Any
from common.gemini_client import get_gemini_client

async def generate_summary(context: List[Dict[str, str]], conversation_id: str, patient_id: Optional[str] = None) -> Dict[str, Any]:
    """
    Generate a summary for a medical conversation

    Args:
        context: Conversation history
        conversation_id: ID of the conversation
        patient_id: ID of the patient

    Returns:
        Dict with summary, tags, and key points
    """
    client = get_gemini_client()

    # Format context for the model
    context_str = ""
    for turn in context:
        if turn["role"] == "user":
            context_str += f"Patient: {turn['content']}\n"
        else:
            context_str += f"Assistant: {turn['content']}\n"

    prompt = f"""
    You are a medical professional summarizing a conversation between a patient and an AI medical assistant.

    Conversation:
    {context_str}

    Please provide:
    1. A concise summary of the conversation (max 3-4 sentences)
    2. 3-5 medical tags or topics discussed
    3. 3-5 key points from the conversation

    Format your response as:
    Summary: [your summary here]
    Tags: [comma-separated list of tags]
    Key Points:
    - [key point 1]
    - [key point 2]
    - [etc.]
    """

    response = await client.generate_content(prompt)
    response_text = response.text.strip()

    # Parse response
    summary = ""
    tags = []
    key_points = []

    section = ""
    for line in response_text.split('\n'):
        line = line.strip()

        if line.startswith("Summary:"):
            section = "summary"
            summary = line[8:].strip()
        elif line.startswith("Tags:"):
            section = "tags"
            tags_text = line[5:].strip()
            tags = [tag.strip() for tag in tags_text.split(',')]
        elif line.startswith("Key Points:"):
            section = "key_points"
        elif section == "summary" and not line.startswith("Tags:"):
            summary += " " + line
        elif section == "key_points" and line.startswith("-"):
            key_point = line[1:].strip()
            if key_point:
                key_points.append(key_point)

    return {
        "summary": summary,
        "tags": tags,
        "key_points": key_points
    }
