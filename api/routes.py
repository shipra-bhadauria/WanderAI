# api/routes.py
import uuid
from fastapi import APIRouter, BackgroundTasks, HTTPException
from loguru import logger
from config import settings
from api.schemas import TripRequest, HITLDecision, TripResponse, StatusResponse, HealthResponse
from graph.graph import wanderai_graph
from graph.state import make_initial_state

router = APIRouter()

# store active sessions — thread_id -> {"config": ..., "status": ..., "error": ...}
# "status" is one of: "processing" | "awaiting_approval" | "error"
# (the graph's own checkpointed state is the source of truth for *where* the
# pipeline is once it's not "processing" — this dict just tracks whether a
# background task currently owns the thread, so /status never blocks on it)
sessions = {}


def _run_pipeline(thread_id: str, initial_state: dict):
    """
    Runs the full planner -> researcher -> optimiser -> writer pipeline
    until it pauses at the HITL interrupt. Executed in a background task
    (FastAPI's threadpool) so the /plan request itself returns immediately
    instead of the caller's HTTP connection blocking for the whole run.

    Each LangGraph node's own name is appended to sessions[thread_id]
    ["completed_nodes"] the moment it finishes — this is what lets
    GET /status show the traveller which real agent (planner, researcher,
    optimiser, writer...) is running right now, instead of a generic
    "processing" spinner.
    """
    config = sessions[thread_id]["config"]
    try:
        for event in wanderai_graph.stream(initial_state, config):
            for node_name, _ in event.items():
                if node_name != "__interrupt__":
                    logger.info(f"Node complete: {node_name}")
                    sessions[thread_id]["completed_nodes"].append(node_name)
        sessions[thread_id]["status"] = "awaiting_approval"
    except Exception as e:
        logger.error(f"Pipeline error: {e}")
        sessions[thread_id]["status"] = "error"
        sessions[thread_id]["error"] = str(e)


def _resume_pipeline(thread_id: str, decision: HITLDecision):
    """
    Applies the human decision and resumes the paused pipeline in the
    background — same non-blocking rationale as _run_pipeline. A "revise"
    or "replan" decision re-runs real (or fallback) research/LLM work, which
    is exactly the slow path that must never block the HTTP response.
    """
    config = sessions[thread_id]["config"]
    try:
        wanderai_graph.update_state(
            config,
            {
                "hitl_status":    decision.status,
                "human_feedback": decision.feedback or "",
                "top_flights":    [decision.selected_flight] if decision.selected_flight else [],
                "top_hotels":     [decision.selected_hotel] if decision.selected_hotel else []
            },
            as_node="hitl"
        )
        for event in wanderai_graph.stream(None, config):
            for node_name, _ in event.items():
                if node_name != "__interrupt__":
                    logger.info(f"Node complete: {node_name}")
                    sessions[thread_id]["completed_nodes"].append(node_name)
        sessions[thread_id]["status"] = "awaiting_approval"
    except Exception as e:
        logger.error(f"Approval error: {e}")
        sessions[thread_id]["status"] = "error"
        sessions[thread_id]["error"] = str(e)


@router.post("/plan", response_model=TripResponse)
async def plan_trip(request: TripRequest, background_tasks: BackgroundTasks):
    """
    Start a new trip planning session.
    Kicks the pipeline off in the background and returns the thread_id
    immediately — the caller polls GET /status/{thread_id} for progress
    and for the final itinerary once pipeline_status is "awaiting_approval".
    """
    thread_id = str(uuid.uuid4())
    config = {"configurable": {"thread_id": thread_id}}

    logger.info(f"New trip request: {request.query} — thread: {thread_id}")

    initial_state = make_initial_state(
        request.query,
        budget=request.budget,
        travellers=request.travellers,
        travel_style=request.travel_style,
        interests=request.interests,
    )

    sessions[thread_id] = {"config": config, "status": "processing", "error": None, "completed_nodes": []}
    background_tasks.add_task(_run_pipeline, thread_id, initial_state)

    return TripResponse(
        thread_id=thread_id,
        status="processing",
        message="Planning your trip — this runs in the background, poll /status for progress"
    )


def _state_response(thread_id: str, current_node: str, pipeline_status: str, values: dict,
                     completed_nodes: list = None) -> StatusResponse:
    return StatusResponse(
        thread_id=thread_id,
        current_node=current_node,
        pipeline_status=pipeline_status,
        completed_nodes=completed_nodes or [],
        destination=values.get("destination", ""),
        origin=values.get("origin", ""),
        destination_country=values.get("destination_country", ""),
        currency_code=values.get("currency_code", ""),
        departure_date=values.get("departure_date", ""),
        return_date=values.get("return_date", ""),
        travellers=values.get("travellers", 2),
        travel_style=values.get("travel_style", "comfort"),
        itinerary=values.get("itinerary", ""),
        top_flights=values.get("top_flights", []),
        top_hotels=values.get("top_hotels", []),
        top_experiences=values.get("top_experiences", []),
        budget_breakdown=values.get("budget_breakdown", {}),
        weather=values.get("weather", []),
        visa_info=values.get("visa_info", {}),
        transport_options=values.get("transport_options", []),
        score_chart_path=values.get("score_chart_path", ""),
        booking_references=values.get("booking_references", []),
        errors=values.get("errors", [])
    )


@router.get("/status/{thread_id}", response_model=StatusResponse)
async def get_status(thread_id: str):
    """Get current state of a trip planning session."""
    if thread_id not in sessions:
        raise HTTPException(status_code=404, detail="Session not found")

    session = sessions[thread_id]
    config = session["config"]

    if session["status"] == "processing":
        # Pipeline is still running in the background. The checkpointer may
        # already have partial state from completed nodes — surface it if
        # so — but pipeline_status stays "processing" so the UI never
        # mistakes a leftover/partial itinerary for a finished one.
        # completed_nodes (updated live by _run_pipeline/_resume_pipeline as
        # each LangGraph node actually finishes) is what lets the UI show
        # real per-agent progress instead of a generic spinner. state.next
        # is written by the checkpointer the instant the PREVIOUS node
        # finishes — i.e. it already names the node currently executing —
        # so we surface it as current_node instead of a flat "processing"
        # string, letting the UI correctly highlight e.g. "writer" during a
        # revise (which skips planner/researcher/optimiser entirely).
        values = {}
        active_node = "processing"
        try:
            state = wanderai_graph.get_state(config)
            values = state.values or {}
            if state.next:
                active_node = state.next[0]
        except Exception:
            pass
        return _state_response(
            thread_id, active_node, "processing", values,
            completed_nodes=session.get("completed_nodes", [])
        )

    if session["status"] == "error":
        return _state_response(
            thread_id, "error", "error",
            {"errors": [session.get("error") or "Unknown error"]},
            completed_nodes=session.get("completed_nodes", [])
        )

    try:
        state = wanderai_graph.get_state(config)
    except Exception as e:
        logger.error(f"Could not read session state: {e}")
        raise HTTPException(status_code=500, detail="Could not read session state")

    values = state.values
    current_node = state.next[0] if state.next else "complete"
    pipeline_status = "complete" if current_node == "complete" else "awaiting_approval"

    return _state_response(
        thread_id, current_node, pipeline_status, values,
        completed_nodes=session.get("completed_nodes", [])
    )


@router.post("/approve", response_model=TripResponse)
async def approve_trip(decision: HITLDecision, background_tasks: BackgroundTasks):
    """
    Submit human decision — approve, revise, or replan.
    Resumes the paused LangGraph pipeline in the background and returns
    immediately; poll GET /status/{thread_id} for the outcome.
    """
    if decision.thread_id not in sessions:
        raise HTTPException(status_code=404, detail="Session not found")

    logger.info(f"HITL decision: {decision.status} — thread: {decision.thread_id}")

    sessions[decision.thread_id]["status"] = "processing"
    sessions[decision.thread_id]["error"] = None
    # fresh per-run progress list — a revise/replan re-runs some nodes, and
    # this keeps /status showing only the CURRENT run's live progress
    # rather than mixing in nodes that finished before this decision
    sessions[decision.thread_id]["completed_nodes"] = []
    background_tasks.add_task(_resume_pipeline, decision.thread_id, decision)

    status_msg = {
        "approved": "Confirming your trip — generating booking references",
        "revise": "Revising your itinerary — please wait",
        "replan": "Replanning your trip from scratch — please wait"
    }.get(decision.status, "Processing your decision")

    return TripResponse(
        thread_id=decision.thread_id,
        status="processing",
        message=status_msg
    )


@router.get("/health", response_model=HealthResponse)
async def health():
    return HealthResponse(
        status="ok",
        service="WanderAI",
        demo_mode=settings.demo_mode,
    )
