# shared/shared_config.py
from typing import Dict, List
from enum import Enum

class PlanType(str, Enum):
    LITE = "lite"
    PRO = "pro"

class ServiceType(str, Enum):
    ORCHESTRATOR = "orchestrator"
    MEMORY = "memory"
    DETECTOR = "detector"
    CHECKPOINT = "checkpoint"
    BILLING = "billing"

# Plan configurations
# PLAN_CONFIGS = {
#     PlanType.LITE: {
#         "max_agents": 5,
#         "available_services": ["checkpoint", "primary", "checklist", "medication", "privacy"],
#         "memory_stack": ["redis", "mongo"],
#         "summarizer_available": False,
#         "human_escalation_available": False,
#         "model_tier": "gemini-flash",
#         "max_context_length": 8000,
#         "rate_limit_per_minute": 100
#     },
#     PlanType.PRO: {
#         "max_agents": 15,
#         "available_services": ["checkpoint", "primary", "checklist", "medication", "nutrition", "privacy"],
#         "memory_stack": ["redis", "mongo", "pinecone"],
#         "summarizer_available": True,
#         "human_escalation_available": True,
#         "model_tier": "gemini-pro",
#         "max_context_length": 32000,
#         "rate_limit_per_minute": 500
#     }
# }


# Plan configurations
PLAN_CONFIGS = {
    PlanType.LITE: {
        "max_agents": 5,
        "available_services": ["checkpoint", "primary", "checklist", "medication", "privacy"],
        "memory_stack": ["redis", "mongo"],
        "summarizer_available": False,
        "human_escalation_available": False,
        "model_tier": "gemini-flash",
        "max_context_length": 8000,
        "rate_limit_per_minute": 100
    },
    PlanType.PRO: {
        "max_agents": 15,
        "available_services": ["checkpoint", "primary", "checklist", "medication", "nutrition", "privacy"],
        "memory_stack": ["redis", "mongo", "pinecone"],
        "summarizer_available": True,
        "human_escalation_available": True,
        "model_tier": "gemini-pro",
        "max_context_length": 32000,
        "rate_limit_per_minute": 500
    }
}



# Service dependencies
SERVICE_DEPENDENCIES = {
    ServiceType.ORCHESTRATOR: [ServiceType.MEMORY],
    ServiceType.DETECTOR: [ServiceType.MEMORY],
    ServiceType.CHECKPOINT: [ServiceType.MEMORY],
}
