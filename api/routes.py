# api/routes.py
import uuid
from fastapi import APIRouter, HTTPException
from loguru import logger
from api.schemas import TripRequest, HITLDecision, TripResponse, StatusResponse
from graph.graph import wanderai_graph

router = APIRouter()

# store active sessions
sessions = {}


@router.post("/plan", response_model=TripResponse)
async def plan_trip(request: TripRequest):
    """
    Start a new trip planning session.
    Runs pipeline until HITL pause.
    Returns thread_id for subsequent calls.
    """
    thread_id = str(uuid.uuid4())
    config = {"configurable": {"thread_id": thread_id}}

    logger.info(f"New trip request: {request.query} — thread: {thread_id}")

    initial_state = {
        "query": request.query,
        "destination": "", "origin": "", "destination_country": "",
        "currency_code": "", "departure_date": "", "return_date": "",
        "budget": request.budget,
        "travellers": request.travellers,
        "travel_style": request.travel_style,
        "interests": request.interests,
        "sub_tasks": [], "cities": [],
        "flights": [], "hotels": [], "attractions": [],
        "weather": [], "exchange_rate": 1.0, "visa_info": {},
        "transport_options": [], "top_flights": [], "top_hotels": [],
        "top_experiences": [], "budget_breakdown": {}, "score_chart_path": "",
        "itinerary": "", "report_draft": "",
        "hitl_status": "pending", "human_feedback": None,
        "final_report": None, "booking_references": [],
        "messages": [], "iteration": 0, "errors": []
    }

    try:
        # run graph until HITL interrupt
        for event in wanderai_graph.stream(initial_state, config):
            for node_name, _ in event.items():
                if node_name != "__interrupt__":
                    logger.info(f"Node complete: {node_name}")

        sessions[thread_id] = config
        return TripResponse(
            thread_id=thread_id,
            status="awaiting_approval",
            message="Itinerary ready — please review and approve"
        )

    except Exception as e:
        logger.error(f"Pipeline error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/status/{thread_id}", response_model=StatusResponse)
async def get_status(thread_id: str):
    """Get current state of a trip planning session."""
    if thread_id not in sessions:
        raise HTTPException(status_code=404, detail="Session not found")

    config = sessions[thread_id]
    state = wanderai_graph.get_state(config)
    values = state.values

    current_node = state.next[0] if state.next else "complete"

    return StatusResponse(
        thread_id=thread_id,
        current_node=current_node,
        destination=values.get("destination", ""),
        itinerary=values.get("itinerary", ""),
        top_flights=values.get("top_flights", []),
        top_hotels=values.get("top_hotels", []),
        top_experiences=values.get("top_experiences", []),
        budget_breakdown=values.get("budget_breakdown", {}),
        weather=values.get("weather", []),
        visa_info=values.get("visa_info", {}),
        score_chart_path=values.get("score_chart_path", ""),
        booking_references=values.get("booking_references", []),
        errors=values.get("errors", [])
    )


@router.post("/approve", response_model=TripResponse)
async def approve_trip(decision: HITLDecision):
    """
    Submit human decision — approve, revise, or replan.
    Resumes the paused LangGraph pipeline.
    """
    if decision.thread_id not in sessions:
        raise HTTPException(status_code=404, detail="Session not found")

    config = sessions[decision.thread_id]
    logger.info(f"HITL decision: {decision.status} — thread: {decision.thread_id}")

    try:
        # update state with human decision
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
        # resume pipeline
        for event in wanderai_graph.stream(None, config):
            for node_name, _ in event.items():
                if node_name != "__interrupt__":
                    logger.info(f"Node complete: {node_name}")

        status_msg = {
            "approved": "Trip confirmed — booking references generated",
            "revise": "Itinerary revised — please review again",
            "replan": "Trip replanned — please review new itinerary"
        }.get(decision.status, "Decision processed")

        return TripResponse(
            thread_id=decision.thread_id,
            status=decision.status,
            message=status_msg
        )

    except Exception as e:
        logger.error(f"Approval error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/health")
async def health():
    return {"status": "ok", "service": "WanderAI"}