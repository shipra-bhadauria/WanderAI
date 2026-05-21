# graph/graph.py
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import MemorySaver
from loguru import logger
from graph.state import TravelState
from graph.nodes import (
    run_planner,
    run_researcher,
    run_optimiser,
    run_writer,
    run_hitl,
    run_notifier,
    route_after_hitl
)


def build_graph():
    """
    Build the WanderAI LangGraph pipeline.
    
    Flow:
    START → planner → researcher → optimiser → writer → hitl → notifier → END
                                                           ↑         |
                                                           |  revise  |
                                                           ←──────────
    """
    logger.info("Building WanderAI graph...")

    # initialise graph with TravelState
    graph = StateGraph(TravelState)

    # add all nodes
    graph.add_node("planner",    run_planner)
    graph.add_node("researcher", run_researcher)
    graph.add_node("optimiser",  run_optimiser)
    graph.add_node("writer",     run_writer)
    graph.add_node("hitl",       run_hitl)
    graph.add_node("notifier",   run_notifier)

    # add edges — defines flow between nodes
    graph.add_edge(START,        "planner")
    graph.add_edge("planner",    "researcher")
    graph.add_edge("researcher", "optimiser")
    graph.add_edge("optimiser",  "writer")
    graph.add_edge("writer",     "hitl")

    # conditional edge after HITL
    # approved → notifier
    # revise   → writer (loop back)
    # replan   → researcher (full restart)
    graph.add_conditional_edges(
        "hitl",
        route_after_hitl,
        {
            "notifier":   "notifier",
            "writer":     "writer",
            "researcher": "researcher"
        }
    )

    graph.add_edge("notifier", END)

    # memory saver enables HITL interrupt + resume
    memory = MemorySaver()
    app = graph.compile(checkpointer=memory)

    logger.info("✅ WanderAI graph built successfully")
    return app


# build graph on import
wanderai_graph = build_graph()


if __name__ == "__main__":
    import uuid
    from graph.state import TravelState

    query = input("Enter your travel request: ").strip()

    # every conversation needs a unique thread_id
    thread_id = str(uuid.uuid4())
    config = {"configurable": {"thread_id": thread_id}}

    initial_state = {
        "query": query,
        "destination": "", "origin": "", "destination_country": "",
        "currency_code": "", "departure_date": "", "return_date": "",
        "budget": 0, "travellers": 2, "travel_style": "comfort",
        "interests": [], "sub_tasks": [], "cities": [],
        "flights": [], "hotels": [], "attractions": [],
        "weather": [], "exchange_rate": 1.0, "visa_info": {},
        "transport_options": [], "top_flights": [], "top_hotels": [],
        "top_experiences": [], "budget_breakdown": {}, "score_chart_path": "",
        "itinerary": "", "report_draft": "",
        "hitl_status": "pending", "human_feedback": None,
        "final_report": None, "booking_references": [],
        "messages": [], "iteration": 0, "errors": []
    }

    print("\n🚀 Running WanderAI pipeline...\n")

    # run graph until it hits HITL interrupt
    for event in wanderai_graph.stream(initial_state, config):
        for node_name, node_output in event.items():
            if node_name != "__interrupt__":
                print(f"✅ {node_name} complete")

    # check if graph paused at HITL
    state = wanderai_graph.get_state(config)
    if state.next == ("hitl",):
        print("\n" + "="*50)
        print("⏸  PIPELINE PAUSED — HITL Review")
        print("="*50)

        # show itinerary preview
        current = state.values
        print(f"\nDestination: {current.get('destination')}")
        print(f"Dates: {current.get('departure_date')} → {current.get('return_date')}")
        print(f"Budget: ₹{current.get('budget'):,}")
        print(f"\nItinerary preview:")
        print(current.get("itinerary", "")[:500])
        print("\n...")

        # human decision
        print("\nWhat would you like to do?")
        print("1. Approve itinerary")
        print("2. Request revision")
        print("3. Replan from scratch")
        choice = input("\nEnter choice (1/2/3): ").strip()

        if choice == "1":
            decision = {"status": "approved", "feedback": ""}
        elif choice == "2":
            feedback = input("What changes do you want? ").strip()
            decision = {"status": "revise", "feedback": feedback}
        else:
            decision = {"status": "replan", "feedback": ""}

        # resume graph with human decision
        print("\n▶️  Resuming pipeline...")
        wanderai_graph.update_state(
            config,
            {"hitl_status": decision["status"], "human_feedback": decision["feedback"]},
            as_node="hitl"
        )

        for event in wanderai_graph.stream(None, config):
            for node_name, node_output in event.items():
                if node_name != "__interrupt__":
                    print(f"✅ {node_name} complete")

    # get final state
    final = wanderai_graph.get_state(config).values
    print("\n" + "="*50)
    print("🎉 TRIP CONFIRMED!")
    print("="*50)
    print(f"\nBooking references:")
    for b in final.get("booking_references", []):
        print(f"  {b['type']}: {b['reference']} — ₹{b['amount']:,}")