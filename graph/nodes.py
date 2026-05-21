# graph/nodes.py
from loguru import logger
from langgraph.types import interrupt
from graph.state import TravelState
from agents.planner import planner_node
from agents.researcher import researcher_node
from agents.optimiser import optimiser_node
from agents.writer import writer_node
from agents.notifier import notifier_node


def run_planner(state: TravelState) -> TravelState:
    """Planner node — extracts travel details from user query."""
    logger.info("━━━ NODE: Planner ━━━")
    return planner_node(state)


def run_researcher(state: TravelState) -> TravelState:
    """Researcher node — calls all tools to gather data."""
    logger.info("━━━ NODE: Researcher ━━━")
    return researcher_node(state)


def run_optimiser(state: TravelState) -> TravelState:
    """Optimiser node — scores and ranks all options."""
    logger.info("━━━ NODE: Optimiser ━━━")
    return optimiser_node(state)


def run_writer(state: TravelState) -> TravelState:
    """Writer node — generates day-by-day itinerary."""
    logger.info("━━━ NODE: Writer ━━━")

    # if human requested revision pass feedback to writer
    if state.get("human_feedback"):
        logger.info(f"Revision requested: {state['human_feedback']}")
        state = {
            **state,
            "query": f"{state['query']}. Additional requirements: {state['human_feedback']}",
            "human_feedback": None
        }

    return writer_node(state)


def run_hitl(state: TravelState) -> TravelState:
    """
    HITL node — pipeline pauses here.
    Human reviews itinerary and approves, modifies, or replans.
    Nothing is booked until human approves.
    """
    logger.info("━━━ NODE: HITL — waiting for human approval ━━━")

    # interrupt() pauses the graph here
    # Streamlit UI sends decision back to resume
    decision = interrupt({
        "itinerary":        state["itinerary"],
        "top_flights":      state["top_flights"],
        "top_hotels":       state["top_hotels"],
        "top_experiences":  state["top_experiences"],
        "budget_breakdown": state["budget_breakdown"],
        "weather":          state["weather"],
        "visa_info":        state["visa_info"],
        "score_chart_path": state["score_chart_path"],
        "message": "Review your itinerary and choose: approve, revise, or replan"
    })

    logger.info(f"Human decision: {decision.get('status')}")

    return {
        **state,
        "hitl_status":    decision.get("status", "pending"),
        "human_feedback": decision.get("feedback", "")
    }


def run_notifier(state: TravelState) -> TravelState:
    """Notifier node — confirms bookings after human approval."""
    logger.info("━━━ NODE: Notifier ━━━")
    return notifier_node(state)


def route_after_hitl(state: TravelState) -> str:
    """
    Conditional edge after HITL.
    Decides which node to go to based on human decision.
    """
    status = state.get("hitl_status", "pending")
    iteration = state.get("iteration", 0)

    if status == "approved":
        logger.info("Routing → Notifier")
        return "notifier"

    elif status == "revise":
        if iteration >= 3:
            logger.warning("Max revisions reached — auto approving")
            return "notifier"
        logger.info(f"Routing → Writer (revision {iteration + 1})")
        return "writer"

    elif status == "replan":
        logger.info("Routing → Researcher (full replan)")
        return "researcher"

    else:
        logger.warning("Unknown status — routing to notifier")
        return "notifier"