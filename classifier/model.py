# File: classifier/model.py
import asyncio
from typing import Tuple
from common.gemini_client import get_gemini_client

async def classify_query(text: str) -> Tuple[bool, float]:
    """
    Classify whether the query is medical or non-medical.

    Args:
        text: The patient's query text

    Returns:
        Tuple[bool, float]: (is_medical, confidence)
    """
    client = get_gemini_client()

    prompt = f"""
    Classify whether the following query is medical-related or not. Respond with only 'medical' or 'non-medical'.

    Query: "{text}"

    Classification:
    """

    response = await client.generate_content(prompt)

    # Process response
    result = response.text.strip().lower()

    if "medical" in result and "non-medical" not in result:
        return True, 0.95  # High confidence for medical queries
    else:
        return False, 0.95  # High confidence for non-medical
