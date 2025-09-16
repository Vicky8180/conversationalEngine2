


"""
Optimized Main entry point for the Conversation Orchestrator service.
This module sets up the FastAPI application and defines the main orchestration endpoint.
"""

import asyncio
import logging
from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime
import httpx
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Response, BackgroundTasks, status, Depends
from common.models import Task
from .auth.validateAPI import get_current_user, JWTClaims

# Import local modules
from orchestrator.models import OrchestratorQuery, OrchestratorResponse
from orchestrator.timing import TimingMetrics
from orchestrator.agents import detect_and_classify_agents
from orchestrator.services import (
    call_checklist_service, call_specialists, call_primary_with_enrichment,
    call_service, http_client, PRIMARY_URL, ensure_http_client
)
from orchestrator.utils import get_conversation_state, ResponseState
from orchestrator.local_state_manager import AgentTracker

# Configure logging - use a more efficient logging setup
logging.basicConfig(level=logging.INFO,
                   format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
_logger = logging.getLogger(__name__)
_global_agent_tracker = AgentTracker()

# Global cache for frequently accessed data
_context_cache = {}
_agent_checklist_mapping = {
    "privacy": "privacy",
    "medication": "medication",
    "nutrition": "nutrition",
    "followup": "followup"
}

# Configuration constants
IMMEDIATE_AGENTS = {"followup", "nutrition"}
HTTP_TIMEOUT = httpx.Timeout(10.0, connect=2.0, read=8.0)
CHECKPOINT_TIMEOUT = httpx.Timeout(5.0)
PRIMARY_TIMEOUT = httpx.Timeout(5.0)

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager with optimized HTTP client setup."""
    global http_client
    limits = httpx.Limits(max_keepalive_connections=50, max_connections=200)
    http_client = httpx.AsyncClient(
        timeout=HTTP_TIMEOUT,
        limits=limits,
        http2=True
    )
    _logger.info("HTTP client initialized with optimized settings")

    # Export the http_client to the services module
    import orchestrator.services
    orchestrator.services.http_client = http_client

    yield

    # Clean up resources
    await http_client.aclose()
    _logger.info("HTTP client closed")

app = FastAPI(title="Conversation Orchestrator", lifespan=lifespan)

@app.on_event("startup")
async def startup_event():
    """Additional startup event handler"""
    ensure_http_client()

class OptimizedOrchestrator:
    """Encapsulates orchestration logic for better modularity and testability."""

    def __init__(self, agent_tracker: AgentTracker):
        self.agent_tracker = agent_tracker
        self._cached_context = None
        self._context_cache_key = None

    def get_agents_without_dependencies(self, agents: List[str]) -> List[str]:
        """Get agents that can be called immediately without dependencies."""
        return [agent for agent in agents if agent in IMMEDIATE_AGENTS]

    def should_skip_agent_due_to_state(self, agent_name: str, state) -> bool:
        """Check if an agent should be skipped based on current state."""
        if agent_name == "privacy" and getattr(state, 'patient_verified', False):
            _logger.info(f"Skipping privacy agent - patient already verified")
            return True
        return False

    def get_agent_checklist_mapping(self, agent_name: str) -> Optional[str]:
        """Map agent names to their associated checklists."""
        return _agent_checklist_mapping.get(agent_name)

    async def get_cached_context(self, state, plan: str, text: str, force_refresh: bool = False) -> List[Dict]:
        """Get context with caching to avoid repeated expensive calls."""
        cache_key = f"{state.conversation_id}_{plan}_{hash(text)}"

        if not force_refresh and self._context_cache_key == cache_key and self._cached_context is not None:
            _logger.info("Using cached context")
            return self._cached_context

        context = await state.get_context(plan=plan, text=text)

        # Ensure context is always a list
        if context is not None and not isinstance(context, list):
            context = [context] if isinstance(context, dict) else []
        else:
            context = context or []

        # Cache the result
        self._cached_context = context
        self._context_cache_key = cache_key

        return context

    async def check_and_update_support_agents(self, state, timing: TimingMetrics) -> List[str]:
        """Check completed checklists and update support agent status."""
        timing.start("support_agent_status_update")

        newly_completed_agents = []

        try:
            completed_checklists = state.get_completed_checklists()

            for agent_name, agent_info in self.agent_tracker.agents.items():
                if agent_info.status == "pending":
                    associated_checklist = self.get_agent_checklist_mapping(agent_name)

                    if associated_checklist and associated_checklist in completed_checklists:
                        self.agent_tracker.mark_completed(agent_name)
                        newly_completed_agents.append(agent_name)
                        _logger.info(f"✓ Support agent '{agent_name}' marked as completed")

        except Exception as e:
            _logger.warning(f"Error updating support agents: {e}")

        finally:
            timing.end("support_agent_status_update")

        return newly_completed_agents

    async def prepare_checkpoint_data(self, query: OrchestratorQuery, state, timing: TimingMetrics) -> Tuple[Optional[str], bool, Optional[Dict]]:
        """Prepare checkpoint-related data efficiently."""
        timing.start("checkpoint_preparation")

        current_checkpoint = state.get_current_checkpoint()
        checkpoint_complete = False
        checklist_result = None

        # Get context early for use in multiple places
        context_task = asyncio.create_task(
            self.get_cached_context(state, query.plan, query.text)
        )

        # Handle new conversation checkpoint generation

        checkpoints_task = None
        print("i am startign new standing before it ")
        if state.is_new_conversation():
            print()
            print("its NEW ONE WE ARE STARTING A NEW CONVERSATION")
            print()

            timing.start("checkpoint_generation")
            checkpoints_task = asyncio.create_task(
                call_service(
                    "http://localhost:8003/generate",
                    {
                        "text": query.text,
                        "conversation_id": query.conversation_id
                    },
                    timing,
                    "checkpoint_generator",
                    timeout=CHECKPOINT_TIMEOUT
                )
            )

        # Handle checkpoint evaluation if current checkpoint exists
        checklist_task = None
        if current_checkpoint:
            timing.start("checkpoint_evaluation")
            context = await context_task
            checklist_task = asyncio.create_task(
                call_checklist_service(
                    query.conversation_id,
                    query.text,
                    current_checkpoint,
                    context,
                    True,  # evaluation_only
                    timing
                )
            )
        else:
            await context_task  # Ensure context task completes

        # Process checkpoint generation results
        if checkpoints_task:
            checkpoint_result = await checkpoints_task
            checkpoints = checkpoint_result.get("checkpoints", [])
            checkpoint_types = checkpoint_result.get("checkpoint_types", "Main")
            task = checkpoint_result.get("task", Task)

            if checkpoints and task:
                state.set_Tasks(checkpoints, task, checkpoint_types)
                current_checkpoint = state.get_current_checkpoint()
                _logger.info(f"Generated {len(checkpoints)} checkpoints")

            timing.end("checkpoint_generation")

        # Process checklist evaluation results
        if checklist_task:
            checklist_result = await checklist_task
            checkpoint_complete = checklist_result.get("checkpoint_complete", False)
            timing.end("checkpoint_evaluation")

            if checkpoint_complete:
                state.mark_checkpoint_complete(current_checkpoint, query.text)
                current_checkpoint = state.get_current_checkpoint()
                _logger.info(f"✓ Checkpoint marked complete, next: '{current_checkpoint}'")

        timing.end("checkpoint_preparation")
        return current_checkpoint, checkpoint_complete, checklist_result

    async def process_sync_specialists(self, sync_agents: List[str], query: OrchestratorQuery,
                                     current_checkpoint: str, state, timing: TimingMetrics,
                                     checklist_result: Optional[Dict] = None) -> Dict[str, Any]:
        """Process synchronous specialists efficiently."""
        timing.start("sync_specialists_processing")

        sync_specialist_responses = {}

        # Add checklist result if available
        if checklist_result and "checklist" in sync_agents:
            sync_specialist_responses["checklist"] = checklist_result
            sync_agents = [s for s in sync_agents if s != "checklist"]
            # Store result in background
            asyncio.create_task(state.set_sync_agent_result("checklist", checklist_result))

        if not sync_agents:
            timing.end("sync_specialists_processing")
            return sync_specialist_responses

        # Determine which agents to call based on task stack and tracker
        task_stack_labels = {task_item["label"] for task_item in state.task_stack}
        agents_to_sync = []

        # Apply filtering rules
        for task_item in state.task_stack:
            if not task_item["is_active"] and task_item["label"] in sync_agents:
                agents_to_sync.append(task_item["label"])

        for agent in sync_agents:
            if agent not in task_stack_labels:
                agents_to_sync.append(agent)

        # Add ready support agents
        ready_support_agents = [
            info.name for info in self.agent_tracker.get_agents_by_status("completed") +
                                 self.agent_tracker.get_agents_by_status("ready")
        ]
        agents_to_sync.extend([agent for agent in ready_support_agents if agent in sync_agents])

        # Remove duplicates
        agents_to_sync = list(set(agents_to_sync))

        if agents_to_sync:
            # Mark agents as calling
            for agent in agents_to_sync:
                self.agent_tracker.mark_calling(agent)

            # Get context for specialists (use cached version)
            context = await self.get_cached_context(state, query.plan, query.text)

            # Call specialists
            sync_results = await call_specialists(
                agents_to_sync,
                query.text,
                query.conversation_id,
                current_checkpoint,
                context,
                timing
            )

            sync_specialist_responses.update(sync_results)

            # Process results in background for better performance
            asyncio.create_task(
                self._process_sync_results_background(sync_results, state)
            )

        timing.end("sync_specialists_processing")
        return sync_specialist_responses

    async def _process_sync_results_background(self, results: Dict[str, Any], state):
        """Process sync specialist results in background."""
        try:
            for agent_name, result in results.items():
                await state.set_sync_agent_result(agent_name, result)

                if result.get("status") == "success":
                    self.agent_tracker.remove_agent(agent_name)
                    _logger.info(f"✓ Agent '{agent_name}' completed successfully")

                    # Handle special cases
                    if agent_name == "privacy":
                        state.patient_verified = True
                else:
                    self.agent_tracker.mark_failed(agent_name)
                    _logger.warning(f"⚠ Agent '{agent_name}' marked as failed")

        except Exception as e:
            _logger.exception(f"Error processing sync results in background: {e}")

# Global orchestrator instance
_orchestrator = OptimizedOrchestrator(_global_agent_tracker)

@app.post("/orchestrate", response_model=OrchestratorResponse)
async def orchestrate_endpoint(
    query: OrchestratorQuery,
    response: Response,
    background_tasks: BackgroundTasks,
    user: JWTClaims = Depends(get_current_user)
):
    """
    Highly optimized main orchestration endpoint.
    """
    timing = TimingMetrics()
    timing.start("total_orchestration")

    try:
        _logger.info(f"⟳ Orchestration start for conversation {query.conversation_id}")



        # 1) Parallel initialization of critical components
        timing.start("parallel_initialization")

        state_task = asyncio.create_task(
            get_conversation_state(query.conversation_id, query.patient_id)
        )

        agents_task = asyncio.create_task(
            detect_and_classify_agents(query.text, timing, query.plan)
        )

        # Wait for both critical tasks
        state, (sync_agents, async_agents, sync_agent_checklists, async_agent_checklists) = await asyncio.gather(
            state_task, agents_task
        )

        timing.end("parallel_initialization")

        # 2) Filter agents and update tracker efficiently
        timing.start("agent_filtering_and_tracking")

        sync_agents = [agent for agent in sync_agents
                      if not _orchestrator.should_skip_agent_due_to_state(agent, state)]
        async_agents = [agent for agent in async_agents
                       if not _orchestrator.should_skip_agent_due_to_state(agent, state)]

        # 2.1) Filter agents by services early to avoid unnecessary operations
        sync_agents = [agent for agent in sync_agents if agent in query.services]
        async_agents = [agent for agent in async_agents if agent in query.services]

        # Filter checklists to match filtered agents
        if sync_agent_checklists:
            sync_agent_checklists = {k: v for k, v in sync_agent_checklists.items() if k in sync_agents}
        if async_agent_checklists:
            async_agent_checklists = {k: v for k, v in async_agent_checklists.items() if k in sync_agents}

        # Update agent tracker
        if sync_agent_checklists:
            _orchestrator.agent_tracker.add_agents(sync_agents, "sync", "pending")
            asyncio.create_task(state.set_sync_agent_checklists(sync_agent_checklists))

        if async_agent_checklists:
            _orchestrator.agent_tracker.add_agents(async_agents, "async", "pending")
            asyncio.create_task(state.set_async_agent_checklists(async_agent_checklists))

        # Mark immediate agents as ready
        immediate_sync = _orchestrator.get_agents_without_dependencies(sync_agents)
        immediate_async = _orchestrator.get_agents_without_dependencies(async_agents)

        for agent in immediate_sync + immediate_async:
            if agent in _orchestrator.agent_tracker.agents:
                _orchestrator.agent_tracker.mark_ready(agent)

        timing.end("agent_filtering_and_tracking")

        # 3) Prepare checkpoint data efficiently
        current_checkpoint, checkpoint_complete, checklist_result = await _orchestrator.prepare_checkpoint_data(
            query, state, timing
        )

        # 4) Update support agents after checkpoint processing
        if checkpoint_complete:
            await _orchestrator.check_and_update_support_agents(state, timing)

        # 5) Get all agents ready for calling - already filtered by services
        ready_sync_agents = [info.name for info in _orchestrator.agent_tracker.get_ready_agents("sync")]
        ready_async_agents = [info.name for info in _orchestrator.agent_tracker.get_ready_agents("async")]

        all_sync_agents = list(set(sync_agents + ready_sync_agents))
        all_async_agents = list(set(async_agents + ready_async_agents))

        # 6) Process synchronous specialists
        sync_specialist_responses = await _orchestrator.process_sync_specialists(
            all_sync_agents, query, current_checkpoint, state, timing, checklist_result
        )

        # 7) Prepare data for primary service call
        timing.start("primary_service_preparation")

        # Get all required data in parallel
        context_task = asyncio.create_task(
            _orchestrator.get_cached_context(state, query.plan, query.text)
        )

        # Check if these methods are async or sync and handle accordingly
        stored_async_results = state.get_async_agent_results()
        if asyncio.iscoroutine(stored_async_results):
            stored_async_task = asyncio.create_task(stored_async_results)
        else:
            stored_async_task = None

        unconsumed_sync_results = state.get_unconsumed_agent_results()
        if asyncio.iscoroutine(unconsumed_sync_results):
            unconsumed_sync_task = asyncio.create_task(unconsumed_sync_results)
        else:
            unconsumed_sync_task = None

        # Wait for async operations
        context = await context_task

        if stored_async_task:
            stored_async_results = await stored_async_task

        if unconsumed_sync_task:
            unconsumed_sync_results = await unconsumed_sync_task

        timing.end("primary_service_preparation")

        # 8) Call primary service
        timing.start("primary_service")

        primary_result = await call_service(
            "http://localhost:8004/process",
            {
                "text": query.text,
                "conversation_id": query.conversation_id,
                "checkpoint": current_checkpoint,
                "context": context,
                "checkpoint_complete": checkpoint_complete,
                "specialist_responses": sync_specialist_responses,
                "async_agent_results": stored_async_results,
                "sync_agent_results": unconsumed_sync_results.get("unconsumed_results", {}),
                "task_stack": getattr(state, "task_stack", []),
                "patient_verified": getattr(state, "patient_verified", False),
                "is_paused": getattr(state, "is_paused", False),
            },
            timing,
            "primary",
            timeout=PRIMARY_TIMEOUT
        )

        timing.end("primary_service")
        print(context,"=============-=============--------------------=>>")
        # 9) Handle response state and async processing
        response_state = ResponseState()
        response_state.requires_human = (
            any(result.get("requires_human", False) for result in sync_specialist_responses.values()) or
            primary_result.get("requires_human", False)
        )

        # 10) Start background tasks for non-critical operations
        background_tasks.add_task(
            _handle_background_operations,
            state, query, primary_result, all_async_agents, current_checkpoint, timing
        )

        # 11) Prepare and return response
        timing.end("total_orchestration")

        # Log performance metrics
        metrics = timing.get_metrics()
        total_time = metrics.get("total_orchestration", 0)
        _logger.info(f"Performance metrics (ms): total={total_time:.2f}")
        _logger.info(f"Detailed timing: {metrics}")

        response.headers["Server-Timing"] = f"total;dur={total_time}"

        return OrchestratorResponse(
            response=primary_result["response"],
            conversation_id=query.conversation_id,
            checkpoints=[],
            checkpoint_progress=[],
            task_stack=getattr(state, "task_stack", []),
            has_summary=getattr(state, "has_summary", False),
            summary=getattr(state, "summary", None),
            key_points=getattr(state, "key_points", []),
            tags=getattr(state, "tags", []),
            requires_human=response_state.requires_human,
            is_paused=getattr(state, "is_paused", False),
            patient_verified=getattr(state, "patient_verified", False),
            async_agent_results=state.async_agent_results,
            sync_agent_results=getattr(state, "sync_agent_results", {}),
            timing_metrics=metrics,
            is_enriched=False
        )

    except Exception as e:
        timing.end("total_orchestration")
        if not isinstance(e, HTTPException):
            _logger.exception("⨯ Orchestration error")
            raise HTTPException(status_code=500, detail=f"Orchestration service error: {str(e)}")
        raise



async def _handle_background_operations(
    state,
    query: OrchestratorQuery,
    primary_result: Dict[str, Any],
    all_async_agents: List[str],
    current_checkpoint: str,
    timing: TimingMetrics
):
    """Handle all background operations that don't need to block the response."""
    try:
        # 1) Update context in background
        context_update_task = asyncio.create_task(
            state.update_context(query.text, primary_result["response"], query.plan)
        )

        # 2) Handle state updates from primary response
        state_updates = {}
        for key in ["updated_task_stack", "is_paused", "pending_agent_invocation",
                   "resume_after_subtask", "patient_verified"]:
            if key in primary_result:
                if key == "updated_task_stack":
                    state.task_stack = primary_result[key]
                else:
                    setattr(state, key, primary_result[key])

        # 3) Process async specialists if needed
        if all_async_agents:
            await _process_async_specialists_background(
                all_async_agents, query, current_checkpoint, state, timing
            )

        # 4) Wait for context update and save state
        await context_update_task
        await state.save()

        _logger.info("Background operations completed successfully")

    except Exception as e:
        _logger.exception(f"Error in background operations: {e}")

async def _process_async_specialists_background(
    async_agents: List[str],
    query: OrchestratorQuery,
    current_checkpoint: str,
    state,
    timing: TimingMetrics
):
    """Process async specialists in background."""
    try:
        # Filter out agents that should be skipped
        filtered_async_agents = [
            agent for agent in async_agents
            if not _orchestrator.should_skip_agent_due_to_state(agent, state)
        ]

        if not filtered_async_agents:
            return

        # Mark agents as calling
        for agent in filtered_async_agents:
            _orchestrator.agent_tracker.mark_calling(agent)

        # Get context (use cached version)
        context = await _orchestrator.get_cached_context(state, query.plan, query.text)

        # Define callback for handling results
        async def handle_async_results(partial_responses):
            for agent_name, agent_response in partial_responses.items():
                await state.set_async_agent_result(agent_name, agent_response)

                if agent_response.get("status") == "success":
                    _orchestrator.agent_tracker.remove_agent(agent_name)
                    _logger.info(f"✓ Async agent '{agent_name}' completed successfully")

                    if agent_name == "privacy":
                        state.patient_verified = True
                else:
                    _orchestrator.agent_tracker.mark_failed(agent_name)
                    _logger.warning(f"⚠ Async agent '{agent_name}' marked as failed")

        # Call async specialists with callback
        await call_specialists(
            filtered_async_agents,
            query.text,
            query.conversation_id,
            current_checkpoint,
            context,
            timing,
            None,
            handle_async_results
        )

    except Exception as e:
        _logger.exception(f"Error processing async specialists: {e}")
        # Mark failed agents
        for agent in async_agents:
            if agent in _orchestrator.agent_tracker.agents:
                _orchestrator.agent_tracker.mark_failed(agent)

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        app,
        host="0.0.0.0",
        port=8002,
        log_level="info",
        workers=4,
        limit_concurrency=200,  # Increased for better throughput
        http="h11",
    )
