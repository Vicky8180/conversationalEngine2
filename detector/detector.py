from typing import List, Dict, Set
from common.gemini_client import get_gemini_client

# Define agent types
AGENT_TYPES = ["primary", "checklist", "nutrition", "intervention"]

# Keyword-based rules
RULE_KEYWORDS: Dict[str, List[str]] = {
    "checklist": ["checklist", "task", "done", "complete", "review"],
    "nutrition": ["food", "diet", "meal", "eat", "nutrition", "restaurant", "sodium", "salt", "calories"],
    "intervention": ["emergency", "panic", "suicide", "angry", "worried", "confused", "unsafe", "pain", "help"],
}

LLM_THRESHOLDS = {
    "checklist": 0.5,
    "nutrition": 0.6,
    "intervention": 0.5
}

# First-pass: rule-based detector
def detect_by_rules(user_input: str) -> Set[str]:
    detected = set()
    input_lower = user_input.lower()

    for agent, keywords in RULE_KEYWORDS.items():
        for keyword in keywords:
            if keyword in input_lower:
                detected.add(agent)
                break

    return detected

# Fallback: LLM-based detector
async def detect_by_llm(user_input: str) -> Dict[str, float]:
    prompt = f"""
You are a classifier that determines which support agents should be triggered for a healthcare conversation.
User said: "{user_input}"

Respond with JSON format indicating probability (0.0 to 1.0) for each of the following agents:
- checklist
- nutrition
- intervention

Example format:
{{
  "checklist": 0.2,
  "nutrition": 0.95,
  "intervention": 0.1
}}
""".strip()

    client = get_gemini_client()
    response = await client.generate_content(prompt)

    try:
        return eval(response.text)  # safer: use json.loads() if response is valid JSON string
    except Exception as e:
        print("Failed to parse Gemini response:", e)
        return {}

# Full detector pipeline
async def detect_agents_to_trigger(user_input: str) -> List[str]:
    detected = detect_by_rules(user_input)

    if detected:
        detected.add("primary")
        return list(detected)

    llm_results = await detect_by_llm(user_input)

    for agent, prob in llm_results.items():
        if prob >= LLM_THRESHOLDS.get(agent, 1.0):  # Default threshold = 1.0
            detected.add(agent)

    detected.add("primary")
    return list(detected)
