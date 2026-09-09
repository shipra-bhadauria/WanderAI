# api/schemas.py
from pydantic import BaseModel
from typing import Optional, List

class TripRequest(BaseModel):
    query: str
    travellers: int = 2
    budget: float = 50000
    travel_style: str = "comfort"
    interests: List[str] = []

class HITLDecision(BaseModel):
    thread_id: str
    status: str        # "approved" | "revise" | "replan"
    feedback: Optional[str] = ""
    selected_flight: Optional[dict] = {}
    selected_hotel: Optional[dict] = {}

class TripResponse(BaseModel):
    thread_id: str
    status: str
    message: str

class StatusResponse(BaseModel):
    thread_id: str
    current_node: str
    # "processing" while a background task is running the pipeline,
    # "awaiting_approval" once it's paused at HITL for review,
    # "complete" once the trip is fully confirmed, "error" on failure.
    pipeline_status: Optional[str] = "ready"
    # names of LangGraph nodes that have actually finished executing in the
    # CURRENT run, in order (e.g. ["planner", "researcher"]) — lets the UI
    # show real per-agent progress instead of a generic spinner
    completed_nodes: Optional[List[str]] = []
    destination: str
    origin: Optional[str] = ""
    destination_country: Optional[str] = ""
    currency_code: Optional[str] = ""
    departure_date: Optional[str] = ""
    return_date: Optional[str] = ""
    travellers: Optional[int] = 2
    travel_style: Optional[str] = "comfort"
    itinerary: Optional[str] = ""
    top_flights: Optional[List[dict]] = []
    top_hotels: Optional[List[dict]] = []
    top_experiences: Optional[List[dict]] = []
    budget_breakdown: Optional[dict] = {}
    weather: Optional[List[dict]] = []
    visa_info: Optional[dict] = {}
    transport_options: Optional[List[dict]] = []
    score_chart_path: Optional[str] = ""
    booking_references: Optional[List[dict]] = []
    errors: Optional[List[str]] = []

class HealthResponse(BaseModel):
    status: str
    service: str
    demo_mode: bool
    version: str = "1.0.0"
