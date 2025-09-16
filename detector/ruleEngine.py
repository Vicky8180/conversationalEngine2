


# detector/ruleEngine.py

import re
import asyncio
import logging
from typing import List, Set, Dict, Any, Optional, Literal, Tuple
from functools import lru_cache
import aiohttp
from datetime import datetime
from enum import Enum
from common.gemini_client import get_gemini_client
import time

# Configure logging
logging.basicConfig(level=logging.INFO,
                   format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
_logger = logging.getLogger(__name__)

PROMPT_TEMPLATE = """
You are a medical assistant. Given the following user input, classify it into one or more of the following categories (if applicable): nutrition, human_intervention, checklist, medication, followup, primary.

Respond only with a list of category names separated by commas. Do not add any explanation.

User Input:
"{text}"
"""

# Plan types
class PlanType(str, Enum):
    LITE = "lite"
    PRO = "pro"

# Optimized timeouts
HTTP_TIMEOUT = 1.0  # Faster timeout for Lite
PRO_HTTP_TIMEOUT = 2.0  # Optimized timeout for Pro
LLM_TIMEOUT = 1.5  # Specific LLM timeout

# HTTP session for API calls
_http_session = None

async def get_http_session() -> aiohttp.ClientSession:
    """Get or create a shared HTTP session with connection pooling"""
    global _http_session
    if _http_session is None or _http_session.closed:
        _http_session = aiohttp.ClientSession(
            connector=aiohttp.TCPConnector(limit=50, limit_per_host=20),
            timeout=aiohttp.ClientTimeout(total=3)
        )
    return _http_session

# Enhanced keyword sets for fast pre-filtering
NUTRITION_KEYWORDS = {
    'diet', 'food', 'meal', 'nutrition', 'eating', 'calorie', 'protein', 'carb', 'fat',
    'vitamin', 'mineral', 'supplement', 'weight', 'vegetarian', 'vegan', 'gluten',
    'dairy', 'allergy', 'intolerance', 'organic', 'processed', 'hunger', 'appetite',
    'craving', 'snack', 'breakfast', 'lunch', 'dinner', 'portion', 'serving',
    'metabolism', 'bmr', 'macros', 'micronutrients', 'fiber', 'sugar', 'sodium',
    'binge', 'restrict', 'purge', 'anorexia', 'bulimia', 'overweight', 'underweight',
    'cholesterol', 'diabetic', 'keto', 'paleo', 'mediterranean', 'intermittent',
    'fasting', 'hydration', 'dehydration', 'water', 'juice', 'smoothie'
}

EMERGENCY_KEYWORDS = {
    'emergency', 'urgent', 'critical', 'severe', 'immediate', 'crisis', 'suicidal',
    'harm', 'bleeding', 'unconscious', 'breathing', 'chest', 'pain', 'seizure',
    '911', 'ambulance', 'dying', 'overdose', 'life-threatening', 'abuse', 'violence',
    'threat', 'danger', 'unsafe', 'trapped', 'scared', 'suicide', 'kill', 'worthless',
    'hopeless', 'heart', 'attack', 'stroke', 'choking', 'allergic', 'reaction',
    'poisoning', 'accident', 'injury', 'trauma', 'shock', 'coma', 'collapse'
}

MEDICATION_KEYWORDS = {
    'medicine', 'medication', 'drug', 'pill', 'capsule', 'tablet', 'dose', 'prescription',
    'meds', 'side', 'effect', 'interaction', 'prescribed', 'pharmacy', 'generic',
    'brand', 'paracetamol', 'ibuprofen', 'aspirin', 'insulin', 'metformin', 'taking',
    'missed', 'forgot', 'stopped', 'antidepressant', 'antihistamine', 'steroid',
    'antibiotic', 'painkiller', 'blood', 'pressure', 'diabetes', 'anxiety',
    'depression', 'migraine', 'asthma', 'cholesterol', 'thyroid', 'hormone'
}

CHECKLIST_KEYWORDS = {
    'symptom', 'check', 'test', 'assessment', 'question', 'progress', 'evaluation',
    'screening', 'questionnaire', 'survey', 'rating', 'scale', 'score', 'measure',
    'phq', 'gad', 'beck', 'hamilton', 'cognitive', 'functional', 'monitor',
    'track', 'diary', 'log', 'record', 'baseline', 'improvement', 'decline'
}

FOLLOWUP_KEYWORDS = {
    'followup', 'follow-up', 'checkin', 'check-in', 'update', 'progress', 'better',
    'improvement', 'since', 'last', 'previously', 'discussed', 'session',
    'recovery', 'getting', 'persisting', 'recurring', 'worsening', 'improved',
    'treatment', 'response', 'working', 'helping', 'returning', 'relapse',
    'setback', 'plateau', 'maintenance', 'stable', 'remission'
}

# Pre-compiled patterns for maximum performance
class PatternSets:
    def __init__(self):
        # LITE PATTERNS - Optimized for speed
        self.LITE_PATTERNS = {
            "nutrition": [
                re.compile(r'\b(?:diet|food|meal|nutrition|eating|calorie|protein|weight|hunger|appetite)\b', re.IGNORECASE),
                re.compile(r'\b(?:vegetarian|vegan|gluten|dairy|allergy|breakfast|lunch|dinner)\b', re.IGNORECASE),
                re.compile(r'\b(?:vitamin|supplement|fiber|sugar|fat|carb|overweight|underweight)\b', re.IGNORECASE),
                re.compile(r'\b(?:keto|paleo|fasting|diabetic|cholesterol|hydration|snack)\b', re.IGNORECASE)
            ],
            "human_intervention": [
                re.compile(r'\b(?:emergency|urgent|critical|severe|immediate|crisis|suicidal|harm)\b', re.IGNORECASE),
                re.compile(r'\b(?:bleeding|unconscious|breathing|chest pain|seizure|911|ambulance)\b', re.IGNORECASE),
                re.compile(r'\b(?:dying|overdose|life-threatening|heart attack|stroke|suicide)\b', re.IGNORECASE),
                re.compile(r'\b(?:abuse|violence|danger|trapped|kill myself|worthless|hopeless)\b', re.IGNORECASE)
            ],
            "checklist": [
                re.compile(r'\b(?:symptom|check|test|assessment|question|progress|evaluation|screening)\b', re.IGNORECASE),
                re.compile(r'\b(?:questionnaire|survey|rating|scale|score|phq|gad|beck)\b', re.IGNORECASE),
                re.compile(r'\b(?:monitor|track|diary|log|baseline|improvement|decline)\b', re.IGNORECASE)
            ],
            "medication": [
                re.compile(r'\b(?:medicine|medication|drug|pill|dose|prescription|meds|pharmacy)\b', re.IGNORECASE),
                re.compile(r'\b(?:side effect|interaction|prescribed|taking|missed|forgot|stopped)\b', re.IGNORECASE),
                re.compile(r'\b(?:paracetamol|ibuprofen|aspirin|insulin|metformin|antidepressant)\b', re.IGNORECASE),
                re.compile(r'\b(?:blood pressure|diabetes|anxiety|depression|thyroid|hormone)\b', re.IGNORECASE)
            ],
            "followup": [
                re.compile(r'\b(?:follow-?up|check-?in|update|progress|feeling better|improvement)\b', re.IGNORECASE),
                re.compile(r'\b(?:since last|previously discussed|last session|recovery|getting better)\b', re.IGNORECASE),
                re.compile(r'\b(?:treatment working|medication helping|symptoms returning|relapse)\b', re.IGNORECASE)
            ],
            "primary": []
        }

        # PRO PATTERNS - Comprehensive and accurate
        self.PRO_PATTERNS = {
            "nutrition": [
                # Basic nutrition terms
                re.compile(r'\b(?:diet|food|meal|nutrition|eating|calorie|protein|carbohydrate|fat|fiber)\b', re.IGNORECASE),
                re.compile(r'\b(?:vitamin|mineral|supplement|nutrient|macro|micro|metabolism|bmr)\b', re.IGNORECASE),

                # Dietary preferences and restrictions
                re.compile(r'\b(?:vegetarian|vegan|gluten-free|dairy-free|lactose|kosher|halal|organic)\b', re.IGNORECASE),
                re.compile(r'\b(?:allergy|intolerance|sensitivity|celiac|crohn|ibs|gastritis)\b', re.IGNORECASE),

                # Weight and body composition
                re.compile(r'\b(?:weight|bmi|overweight|underweight|obesity|lean|muscle|body fat)\b', re.IGNORECASE),
                re.compile(r'\b(?:portion|serving|hunger|appetite|craving|satiety|fullness)\b', re.IGNORECASE),

                # Meal patterns and timing
                re.compile(r'\b(?:breakfast|lunch|dinner|snack|meal timing|intermittent fasting|skip meals)\b', re.IGNORECASE),
                re.compile(r'\b(?:keto|ketogenic|paleo|mediterranean|dash|low-carb|high-protein)\b', re.IGNORECASE),

                # Eating disorders and behaviors
                re.compile(r'\b(?:eating disorder|anorexia|bulimia|binge|restrict|purge|body image)\b', re.IGNORECASE),
                re.compile(r'\b(?:emotional eating|stress eating|mindful eating|food anxiety)\b', re.IGNORECASE),

                # Hydration and beverages
                re.compile(r'\b(?:water|hydration|dehydration|juice|smoothie|alcohol|caffeine)\b', re.IGNORECASE),

                # Medical nutrition
                re.compile(r'\b(?:diabetic diet|heart healthy|renal diet|sodium restriction|cholesterol)\b', re.IGNORECASE)
            ],

            "human_intervention": [
                # Immediate emergencies
                re.compile(r'\b(?:emergency|urgent|critical|severe|immediate|life-threatening|crisis)\b', re.IGNORECASE),
                re.compile(r'\b(?:911|ambulance|hospital|er|emergency room|paramedic|first aid)\b', re.IGNORECASE),

                # Medical emergencies
                re.compile(r'\b(?:heart attack|stroke|seizure|allergic reaction|anaphylaxis|overdose)\b', re.IGNORECASE),
                re.compile(r'\b(?:bleeding|hemorrhage|unconscious|unresponsive|difficulty breathing|choking)\b', re.IGNORECASE),
                re.compile(r'\b(?:chest pain|shortness of breath|severe pain|loss of consciousness)\b', re.IGNORECASE),

                # Mental health crises
                re.compile(r'\b(?:suicidal|suicide|kill myself|end my life|no point living|worthless)\b', re.IGNORECASE),
                re.compile(r'\b(?:self harm|cut myself|hurt myself|want to die|hopeless|helpless)\b', re.IGNORECASE),
                re.compile(r'\b(?:psychotic|hallucination|delusion|paranoid|manic episode)\b', re.IGNORECASE),

                # Violence and abuse
                re.compile(r'\b(?:abuse|violence|assault|rape|domestic violence|threatened|attacked)\b', re.IGNORECASE),
                re.compile(r'\b(?:danger|unsafe|trapped|scared for life|need help now|someone hurt me)\b', re.IGNORECASE),

                # Substance abuse emergencies
                re.compile(r'\b(?:overdose|poisoning|toxic|withdrawal|detox|addiction crisis)\b', re.IGNORECASE)
            ],

            "checklist": [
                # Assessment tools
                re.compile(r'\b(?:assessment|evaluation|screening|questionnaire|survey|checklist)\b', re.IGNORECASE),
                re.compile(r'\b(?:phq-9|gad-7|beck|hamilton|mini mental|mmse|moca|ace)\b', re.IGNORECASE),
                re.compile(r'\b(?:rating scale|score|measure|inventory|index|test|exam)\b', re.IGNORECASE),

                # Symptom tracking
                re.compile(r'\b(?:symptom|symptoms|track|monitor|log|diary|record|progress)\b', re.IGNORECASE),
                re.compile(r'\b(?:baseline|improvement|decline|worsening|stable|fluctuating)\b', re.IGNORECASE),

                # Functional assessments
                re.compile(r'\b(?:functional|cognitive|mental status|memory|concentration|attention)\b', re.IGNORECASE),
                re.compile(r'\b(?:activities of daily living|adl|quality of life|disability|impairment)\b', re.IGNORECASE),

                # Diagnostic criteria
                re.compile(r'\b(?:criteria|diagnostic|dsm|icd|classification|category|type)\b', re.IGNORECASE)
            ],

            "medication": [
                # General medication terms
                re.compile(r'\b(?:medicine|medication|drug|pharmaceutical|prescription|rx|meds)\b', re.IGNORECASE),
                re.compile(r'\b(?:pill|tablet|capsule|liquid|injection|patch|cream|ointment)\b', re.IGNORECASE),

                # Dosage and administration
                re.compile(r'\b(?:dose|dosage|mg|ml|mcg|units|twice daily|once daily|prn|as needed)\b', re.IGNORECASE),
                re.compile(r'\b(?:morning|evening|bedtime|with food|empty stomach|before meals)\b', re.IGNORECASE),

                # Medication management
                re.compile(r'\b(?:taking|missed|forgot|skipped|stopped|started|changed|increased|decreased)\b', re.IGNORECASE),
                re.compile(r'\b(?:refill|pharmacy|generic|brand|insurance|cost|affordable)\b', re.IGNORECASE),

                # Effects and interactions
                re.compile(r'\b(?:side effect|adverse|reaction|interaction|contraindication|allergy)\b', re.IGNORECASE),
                re.compile(r'\b(?:effective|working|helping|not working|tolerance|dependence)\b', re.IGNORECASE),

                # Specific medication classes
                re.compile(r'\b(?:antidepressant|ssri|snri|antipsychotic|mood stabilizer|anxiolytic)\b', re.IGNORECASE),
                re.compile(r'\b(?:antihistamine|decongestant|steroid|antibiotic|painkiller|nsaid)\b', re.IGNORECASE),
                re.compile(r'\b(?:blood pressure|diabetes|cholesterol|thyroid|hormone|birth control)\b', re.IGNORECASE),

                # Common medications
                re.compile(r'\b(?:paracetamol|acetaminophen|ibuprofen|aspirin|insulin|metformin)\b', re.IGNORECASE),
                re.compile(r'\b(?:lisinopril|atorvastatin|omeprazole|sertraline|fluoxetine|lorazepam)\b', re.IGNORECASE),

                # Medical conditions requiring medication
                re.compile(r'\b(?:hypertension|diabetes|depression|anxiety|bipolar|schizophrenia)\b', re.IGNORECASE),
                re.compile(r'\b(?:arthritis|asthma|copd|heart disease|migraine|epilepsy)\b', re.IGNORECASE)
            ],

            "followup": [
                # Follow-up terminology
                re.compile(r'\b(?:follow-?up|followup|check-?in|checkin|update|progress report)\b', re.IGNORECASE),
                re.compile(r'\b(?:since last|after our|previously discussed|last time|last session)\b', re.IGNORECASE),

                # Progress indicators
                re.compile(r'\b(?:better|worse|same|improved|declined|stable|fluctuating)\b', re.IGNORECASE),
                re.compile(r'\b(?:progress|improvement|recovery|healing|getting better|feeling better)\b', re.IGNORECASE),

                # Treatment response
                re.compile(r'\b(?:treatment working|medication helping|therapy effective|response)\b', re.IGNORECASE),
                re.compile(r'\b(?:side effects|tolerance|compliance|adherence|missed doses)\b', re.IGNORECASE),

                # Symptom changes
                re.compile(r'\b(?:symptoms returning|relapse|setback|breakthrough|recurrence)\b', re.IGNORECASE),
                re.compile(r'\b(?:remission|maintenance|plateau|sustained|consistent)\b', re.IGNORECASE),

                # Continuity of care
                re.compile(r'\b(?:continuing|ongoing|long-term|chronic|management|maintenance)\b', re.IGNORECASE)
            ],

            "primary": []
        }

# Initialize pattern sets
_patterns = PatternSets()

# Fast keyword-based pre-filtering
def _quick_keyword_check(text_lower: str) -> Set[str]:
    """Ultra-fast keyword-based pre-filtering"""
    potential_agents = set()

    # Check for keywords in each category
    if any(keyword in text_lower for keyword in NUTRITION_KEYWORDS):
        potential_agents.add("nutrition")

    if any(keyword in text_lower for keyword in EMERGENCY_KEYWORDS):
        potential_agents.add("human_intervention")

    if any(keyword in text_lower for keyword in MEDICATION_KEYWORDS):
        potential_agents.add("medication")

    if any(keyword in text_lower for keyword in CHECKLIST_KEYWORDS):
        potential_agents.add("checklist")

    if any(keyword in text_lower for keyword in FOLLOWUP_KEYWORDS):
        potential_agents.add("followup")

    return potential_agents

# Optimized pattern matching for Lite (super fast)
@lru_cache(maxsize=1024)
def _check_lite_patterns(text: str) -> Set[str]:
    """Ultra-fast pattern matching for Lite plan"""
    matched_agents = {'primary'}
    text_lower = text.lower()

    # Pre-filter with keywords first
    potential_agents = _quick_keyword_check(text_lower)

    # Only run regex on potentially matching agents
    for agent in potential_agents:
        if agent in _patterns.LITE_PATTERNS:
            for pattern in _patterns.LITE_PATTERNS[agent]:
                if pattern.search(text_lower):
                    matched_agents.add(agent)
                    break  # Found match, move to next agent

    return matched_agents

# Enhanced pattern matching for Pro (accurate but optimized)
@lru_cache(maxsize=512)
def _check_pro_patterns(text: str) -> Tuple[Set[str], Dict[str, int]]:
    """Comprehensive pattern matching for Pro plan with confidence scoring"""
    matched_agents = {'primary'}
    agent_scores = {}
    text_lower = text.lower()

    # Pre-filter with keywords
    potential_agents = _quick_keyword_check(text_lower)

    # Detailed pattern matching only for potential agents
    for agent in potential_agents:
        if agent in _patterns.PRO_PATTERNS:
            score = 0
            matches_found = False

            for pattern in _patterns.PRO_PATTERNS[agent]:
                matches = pattern.findall(text_lower)
                if matches:
                    matches_found = True
                    score += len(matches)

            if matches_found:
                matched_agents.add(agent)
                agent_scores[agent] = score

    return matched_agents, agent_scores

# Optimized LLM detection with better error handling
async def _check_llm_detection(text: str, timeout: float = LLM_TIMEOUT) -> List[str]:
    """Optimized Gemini LLM detection with timeout and error handling"""
    try:
        client = get_gemini_client()
        prompt = PROMPT_TEMPLATE.format(text=text.strip()[:500])  # Limit text length for speed

        # Create task with timeout
        async def gemini_call():
            response = await client.generate_content(prompt)
            if hasattr(response, "text") and response.text:
                # Clean and parse response
                agents_text = response.text.strip().lower()
                agents = [agent.strip() for agent in agents_text.split(",") if agent.strip()]
                # Filter valid agents
                valid_agents = [agent for agent in agents if agent in
                              {'nutrition', 'human_intervention', 'checklist', 'medication', 'followup', 'primary'}]
                return valid_agents
            return []

        return await asyncio.wait_for(gemini_call(), timeout=timeout)

    except asyncio.TimeoutError:
        _logger.warning(f"LLM detection timed out after {timeout}s")
        return []
    except Exception as e:
        _logger.error(f"LLM detection error: {e}")
        return []

# Ultra-fast Lite detection
async def detect_agents_lite(text: str) -> List[str]:
    """
    Ultra-fast Lite plan detection - Rule-based only with aggressive optimization

    Args:
        text: The user's message text

    Returns:
        List of agent names that should be triggered
    """
    start_time = time.perf_counter()

    # Lightning-fast pattern matching
    pattern_agents = _check_lite_patterns(text)

    # Quick prioritization
    final_agents = list(pattern_agents)
    if "human_intervention" in final_agents:
        final_agents.remove("human_intervention")
        final_agents.insert(0, "human_intervention")

    detection_time = (time.perf_counter() - start_time) * 1000
    _logger.info(f"Lite detection: {detection_time:.1f}ms - agents: {final_agents}")

    return final_agents

# Optimized Pro detection with parallel processing
async def detect_agents_pro(text: str) -> List[str]:
    """
    Optimized Pro plan detection - Rule-based + LLM with parallel processing

    Args:
        text: The user's message text

    Returns:
        List of agent names that should be triggered
    """
    start_time = time.perf_counter()

    # Start both pattern and LLM detection in parallel
    pattern_task = asyncio.create_task(_run_pro_patterns(text))
    llm_task = asyncio.create_task(_check_llm_detection(text))

    try:
        # Wait for both with timeout
        pattern_result, llm_agents = await asyncio.gather(
            pattern_task,
            asyncio.wait_for(llm_task, timeout=LLM_TIMEOUT),
            return_exceptions=True
        )

        # Handle results
        if isinstance(pattern_result, Exception):
            _logger.error(f"Pattern detection error: {pattern_result}")
            pattern_agents, agent_scores = {'primary'}, {}
        else:
            pattern_agents, agent_scores = pattern_result

        if isinstance(llm_agents, (asyncio.TimeoutError, Exception)):
            _logger.warning("LLM detection failed, using patterns only")
            llm_agents = []

        # Merge results intelligently
        all_agents = pattern_agents.union(set(llm_agents))

        # Smart prioritization
        final_agents = await _prioritize_pro_agents(list(all_agents), text, agent_scores)

        detection_time = (time.perf_counter() - start_time) * 1000
        _logger.info(f"Pro detection: {detection_time:.1f}ms - pattern: {len(pattern_agents)}, LLM: {len(llm_agents)}, final: {final_agents}")

        return final_agents

    except Exception as e:
        _logger.error(f"Pro detection error: {e}")
        # Fallback to pattern-only
        try:
            pattern_agents, _ = _check_pro_patterns(text)
            detection_time = (time.perf_counter() - start_time) * 1000
            _logger.info(f"Pro detection fallback: {detection_time:.1f}ms - agents: {list(pattern_agents)}")
            return list(pattern_agents)
        except:
            return ['primary']

async def _run_pro_patterns(text: str) -> Tuple[Set[str], Dict[str, int]]:
    """Run Pro pattern detection asynchronously"""
    return _check_pro_patterns(text)

async def _prioritize_pro_agents(agents: List[str], text: str, agent_scores: Dict[str, int]) -> List[str]:
    """Enhanced prioritization for Pro plan with confidence scores"""
    if not agents:
        return ['primary']

    # Emergency detection with high confidence
    if "human_intervention" in agents:
        emergency_score = agent_scores.get("human_intervention", 0)
        if emergency_score >= 2:  # High confidence emergency
            agents = ["human_intervention"] + [a for a in agents if a != "human_intervention"]
            _logger.warning(f"High confidence emergency detected (score: {emergency_score})")

    # Priority ordering based on medical importance and scores
    priority_weights = {
        "human_intervention": 100,
        "medication": 80,
        "checklist": 60,
        "followup": 40,
        "nutrition": 20,
        "primary": 10
    }

    # Sort by priority weight + confidence score
    def sort_key(agent):
        priority = priority_weights.get(agent, 0)
        confidence = agent_scores.get(agent, 1)
        return -(priority + confidence * 5)  # Higher scores first

    sorted_agents = sorted(agents, key=sort_key)

    # Ensure primary is always included and at the end if not prioritized
    if 'primary' in sorted_agents:
        sorted_agents.remove('primary')
    sorted_agents.append('primary')

    return sorted_agents

# Main detection function
async def detect_agents_to_trigger(text: str, plan_type: PlanType = PlanType.LITE) -> List[str]:
    """
    Optimized main detection function

    Args:
        text: The user's message text
        plan_type: The user's plan type (lite or pro)

    Returns:
        List of agent names that should be triggered
    """
    if not text or not text.strip():
        return ['primary']

    if plan_type == PlanType.LITE:
        return await detect_agents_lite(text)
    elif plan_type == PlanType.PRO:
        return await detect_agents_pro(text)
    else:
        _logger.warning(f"Unknown plan type: {plan_type}, defaulting to Lite")
        return await detect_agents_lite(text)

# Enhanced analytics function
async def get_detection_stats(text: str, plan_type: PlanType) -> Dict[str, Any]:
    """Get comprehensive detection statistics for analytics"""
    start_time = time.perf_counter()

    agents = await detect_agents_to_trigger(text, plan_type)

    end_time = time.perf_counter()
    detection_time_ms = (end_time - start_time) * 1000

    # Additional stats
    text_length = len(text)
    word_count = len(text.split())

    return {
        "agents": agents,
        "plan_type": plan_type.value,
        "detection_method": "optimized_rule_based" if plan_type == PlanType.LITE else "optimized_hybrid",
        "detection_time_ms": round(detection_time_ms, 2),
        "text_length": text_length,
        "word_count": word_count,
        "agent_count": len(agents),
        "has_emergency": "human_intervention" in agents,
        "timestamp": datetime.now().isoformat(),
        "performance_tier": "fast" if detection_time_ms < 50 else "normal" if detection_time_ms < 200 else "slow"
    }

# Health check with performance metrics
async def health_check() -> Dict[str, Any]:
    """Comprehensive health check with performance benchmarks"""
    try:
        # Test Lite performance
        test_text = "I have chest pain and difficulty breathing"
        lite_start = time.perf_counter()
        lite_result = await detect_agents_lite(test_text)
        lite_time = (time.perf_counter() - lite_start) * 1000

        # Test Pro performance
        pro_start = time.perf_counter()
        pro_result = await detect_agents_pro(test_text)
        pro_time = (time.perf_counter() - pro_start) * 1000

        # Test LLM connectivity
        llm_start = time.perf_counter()
        llm_test = await _check_llm_detection("test message", timeout=1.0)
        llm_time = (time.perf_counter() - llm_start) * 1000
        llm_status = "available" if llm_test is not None else "unavailable"

        return {
            "status": "healthy",
            "lite_detection": {
                "status": "working",
                "performance_ms": round(lite_time, 2),
                "agents_detected": lite_result
            },
            "pro_detection": {
                "status": "working",
                "performance_ms": round(pro_time, 2),
                "agents_detected": pro_result
            },
            "llm_service": {
                "status": llm_status,
                "response_time_ms": round(llm_time, 2)
            },
            "rules_loaded": {
                "lite_patterns": sum(len(patterns) for patterns in _patterns.LITE_PATTERNS.values()),
                "pro_patterns": sum(len(patterns) for patterns in _patterns.PRO_PATTERNS.values()),
                "keyword_sets": len(NUTRITION_KEYWORDS) + len(EMERGENCY_KEYWORDS) + len(MEDICATION_KEYWORDS) + len(CHECKLIST_KEYWORDS) + len(FOLLOWUP_KEYWORDS)
            },
            "performance_benchmarks": {
                "lite_target_ms": "< 10ms",
                "pro_target_ms": "< 100ms",
                "lite_actual_ms": round(lite_time, 2),
                "pro_actual_ms": round(pro_time, 2),
                "lite_meets_target": lite_time < 10,
                "pro_meets_target": pro_time < 100
            },
            "cache_stats": {
                "lite_cache_size": _check_lite_patterns.cache_info().currsize,
                "lite_cache_hits": _check_lite_patterns.cache_info().hits,
                "pro_cache_size": _check_pro_patterns.cache_info().currsize,
                "pro_cache_hits": _check_pro_patterns.cache_info().hits
            },
            "timestamp": datetime.now().isoformat()
        }
    except Exception as e:
        return {
            "status": "unhealthy",
            "error": str(e),
            "timestamp": datetime.now().isoformat()
        }

# Batch processing for multiple texts (useful for analytics)
async def batch_detect_agents(texts: List[str], plan_type: PlanType = PlanType.LITE) -> List[Dict[str, Any]]:
    """
    Process multiple texts in batch for better performance

    Args:
        texts: List of text messages to process
        plan_type: Plan type to use for all texts

    Returns:
        List of detection results with stats
    """
    if not texts:
        return []

    start_time = time.perf_counter()

    # Process in parallel batches to avoid overwhelming the system
    batch_size = 10 if plan_type == PlanType.LITE else 5
    results = []

    for i in range(0, len(texts), batch_size):
        batch = texts[i:i + batch_size]

        # Process batch in parallel
        batch_tasks = [detect_agents_to_trigger(text, plan_type) for text in batch]
        batch_results = await asyncio.gather(*batch_tasks, return_exceptions=True)

        # Compile results
        for j, (text, agents_result) in enumerate(zip(batch, batch_results)):
            if isinstance(agents_result, Exception):
                agents = ['primary']
                error = str(agents_result)
            else:
                agents = agents_result
                error = None

            results.append({
                "index": i + j,
                "text": text[:100] + "..." if len(text) > 100 else text,
                "agents": agents,
                "agent_count": len(agents),
                "has_emergency": "human_intervention" in agents,
                "error": error,
                "text_length": len(text)
            })

    total_time = (time.perf_counter() - start_time) * 1000

    # Add batch summary
    summary = {
        "batch_summary": {
            "total_texts": len(texts),
            "total_time_ms": round(total_time, 2),
            "avg_time_per_text_ms": round(total_time / len(texts), 2),
            "plan_type": plan_type.value,
            "errors": sum(1 for r in results if r.get("error")),
            "emergency_cases": sum(1 for r in results if r.get("has_emergency")),
            "timestamp": datetime.now().isoformat()
        },
        "results": results
    }

    return [summary]

# Cache management functions
def clear_detection_cache():
    """Clear all detection caches to free memory"""
    _check_lite_patterns.cache_clear()
    _check_pro_patterns.cache_clear()
    _logger.info("Detection caches cleared")

def get_cache_stats() -> Dict[str, Any]:
    """Get detailed cache statistics"""
    lite_info = _check_lite_patterns.cache_info()
    pro_info = _check_pro_patterns.cache_info()

    return {
        "lite_cache": {
            "size": lite_info.currsize,
            "max_size": lite_info.maxsize,
            "hits": lite_info.hits,
            "misses": lite_info.misses,
            "hit_rate": lite_info.hits / (lite_info.hits + lite_info.misses) if (lite_info.hits + lite_info.misses) > 0 else 0
        },
        "pro_cache": {
            "size": pro_info.currsize,
            "max_size": pro_info.maxsize,
            "hits": pro_info.hits,
            "misses": pro_info.misses,
            "hit_rate": pro_info.hits / (pro_info.hits + pro_info.misses) if (pro_info.hits + pro_info.misses) > 0 else 0
        }
    }

# Cleanup function for proper resource management
async def cleanup():
    """Clean up resources and close connections"""
    global _http_session
    if _http_session and not _http_session.closed:
        await _http_session.close()
        _http_session = None

    clear_detection_cache()
    _logger.info("Rule engine cleanup completed")

# Export main functions
__all__ = [
    'detect_agents_to_trigger',
    'detect_agents_lite',
    'detect_agents_pro',
    'get_detection_stats',
    'batch_detect_agents',
    'health_check',
    'clear_detection_cache',
    'get_cache_stats',
    'cleanup',
    'PlanType'
]
