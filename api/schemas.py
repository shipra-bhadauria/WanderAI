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
    destination: str
    itinerary: Optional[str] = ""
    top_flights: Optional[List[dict]] = []
    top_hotels: Optional[List[dict]] = []
    top_experiences: Optional[List[dict]] = []
    budget_breakdown: Optional[dict] = {}
    weather: Optional[List[dict]] = []
    visa_info: Optional[dict] = {}
    score_chart_path: Optional[str] = ""
    booking_references: Optional[List[dict]] = []
    errors: Optional[List[str]] = []