# graph/state.py
from typing import TypedDict, Annotated, List, Optional
from langgraph.graph.message import add_messages

class TravelState(TypedDict):

    # --- INPUT ---
    query: str                        # "3 days in Paris, budget ₹80,000"
    destination: str                  # "Paris, France"
    origin: str                       # "Mumbai, India"
    departure_date: str               # "2025-08-15"
    return_date: str                  # "2025-08-18"
    budget: float                     # 80000.0
    travellers: int                   # 2
    travel_style: str                 # "budget" | "comfort" | "luxury"
    interests: List[str]              # ["museums", "food", "photography"]

    # --- PLANNER OUTPUT ---
    sub_tasks: List[str]
    cities: List[str]               # all cities in the trip             # list of research tasks
    destination_country: str          # "France"
    currency_code: str                # "EUR"

    # --- RESEARCHER OUTPUT ---
    flights: List[dict]               # raw flight options
    hotels: List[dict]                # raw hotel options
    attractions: List[dict]           # things to do
    weather: List[dict]               # forecast per day
    exchange_rate: float              # 1 EUR = ₹91.2
    visa_info: dict                   # visa requirements
    transport_options: List[dict]     # trains, cabs, metro

    # --- OPTIMISER OUTPUT ---
    top_flights: List[dict]           # top 3 scored flights
    top_hotels: List[dict]            # top 3 scored hotels
    top_experiences: List[dict]       # top experiences matched to interests
    budget_breakdown: dict            # allocated budget per category
    score_chart_path: str             # path to saved matplotlib chart

    # --- WRITER OUTPUT ---
    itinerary: str                    # full day-by-day markdown itinerary
    report_draft: str                 # complete trip report

    # --- HITL ---
    hitl_status: str                  # "pending" | "approved" | "revise"
    human_feedback: Optional[str]     # reviewer notes if revising

    # --- NOTIFIER OUTPUT ---
    final_report: Optional[str]       # approved final report
    booking_references: List[dict]    # mock booking confirmations

    # --- INTERNAL ---
    messages: Annotated[list, add_messages]
    iteration: int                    # revision count
    errors: List[str]                 # non-fatal errors