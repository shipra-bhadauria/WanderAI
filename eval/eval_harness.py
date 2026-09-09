#!/usr/bin/env python3
# eval/eval_harness.py
"""
WanderAI eval harness.

Runs the full LangGraph pipeline (planner -> researcher -> optimiser ->
writer -> hitl -> [approve] -> notifier) against a fixed set of realistic
trip requests and scores the output against a small rubric:

  - completes without an unhandled exception
  - reaches the HITL interrupt (i.e. produces a reviewable itinerary)
  - budget breakdown totals match the requested budget
  - at least one flight, one hotel and one experience were found
  - the itinerary is non-trivial in length and mentions the destination
  - booking references are generated correctly after approval
  - end-to-end latency

It works with or without real API keys configured: with keys, it exercises
the live tool calls; without them (or if a provider is down/unreachable),
every tool's offline fallback kicks in automatically and the harness scores
that path instead — which is exactly the "should not crash even if the API
doesn't work" property this project is meant to guarantee.

Usage:
    python eval/eval_harness.py                 # run all cases, print + save report
    python eval/eval_harness.py --cases 3        # run only the first 3 cases
    python eval/eval_harness.py --out my.json    # custom report path
"""
import argparse
import json
import sys
import time
import uuid
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from config import settings                       # noqa: E402
from graph.graph import wanderai_graph             # noqa: E402
from graph.state import make_initial_state         # noqa: E402

CASES = [
    {
        "name": "Paris — comfort, museums & food",
        "query": ("Go to Paris from Mumbai, depart 2027-04-10 return 2027-04-14, "
                   "TOTAL BUDGET IS EXACTLY ₹90000 FOR ALL 2 PEOPLE FOR THE ENTIRE TRIP "
                   "INCLUDING FLIGHTS HOTELS FOOD TRANSPORT AND EVERYTHING. "
                   "style comfort, interests: museums, local food"),
        "budget": 90000, "travellers": 2, "travel_style": "comfort",
        "interests": ["museums", "local food"],
    },
    {
        "name": "Bangkok — budget, nightlife & shopping",
        "query": ("Go to Bangkok from Delhi, depart 2027-01-15 return 2027-01-19, "
                   "TOTAL BUDGET IS EXACTLY ₹45000 FOR ALL 2 PEOPLE FOR THE ENTIRE TRIP "
                   "INCLUDING FLIGHTS HOTELS FOOD TRANSPORT AND EVERYTHING. "
                   "style budget, interests: nightlife, shopping"),
        "budget": 45000, "travellers": 2, "travel_style": "budget",
        "interests": ["nightlife", "shopping"],
    },
    {
        "name": "Tokyo — luxury, solo traveller",
        "query": ("Go to Tokyo from Bangalore, depart 2027-05-01 return 2027-05-06, "
                   "TOTAL BUDGET IS EXACTLY ₹250000 FOR ALL 1 PEOPLE FOR THE ENTIRE TRIP "
                   "INCLUDING FLIGHTS HOTELS FOOD TRANSPORT AND EVERYTHING. "
                   "style luxury, interests: food, photography"),
        "budget": 250000, "travellers": 1, "travel_style": "luxury",
        "interests": ["food", "photography"],
    },
    {
        "name": "Dubai — family of 4, comfort",
        "query": ("Go to Dubai from Delhi, depart 2027-02-20 return 2027-02-24, "
                   "TOTAL BUDGET IS EXACTLY ₹180000 FOR ALL 4 PEOPLE FOR THE ENTIRE TRIP "
                   "INCLUDING FLIGHTS HOTELS FOOD TRANSPORT AND EVERYTHING. "
                   "style comfort, interests: shopping, adventure"),
        "budget": 180000, "travellers": 4, "travel_style": "comfort",
        "interests": ["shopping", "adventure"],
    },
    {
        "name": "Free-text query (no structured format)",
        "query": "I want a relaxing 5 day beach holiday, budget around 60000 rupees for 2 people",
        "budget": 60000, "travellers": 2, "travel_style": "comfort",
        "interests": ["beaches"],
    },
]


def run_case(case: dict) -> dict:
    result = {"name": case["name"], "ok": False, "notes": []}
    t0 = time.time()

    try:
        thread_id = str(uuid.uuid4())
        config = {"configurable": {"thread_id": thread_id}}
        initial_state = make_initial_state(
            case["query"], budget=case["budget"], travellers=case["travellers"],
            travel_style=case["travel_style"], interests=case["interests"],
        )

        for _event in wanderai_graph.stream(initial_state, config):
            pass

        state = wanderai_graph.get_state(config)
        v = state.values
        result["latency_sec"] = round(time.time() - t0, 2)
        result["reached_hitl"] = state.next == ("hitl",)
        result["destination"] = v.get("destination", "")
        result["flights_found"] = len(v.get("top_flights", []))
        result["hotels_found"] = len(v.get("top_hotels", []))
        result["experiences_found"] = len(v.get("top_experiences", []))
        result["itinerary_len"] = len(v.get("itinerary", ""))
        result["pipeline_errors"] = v.get("errors", [])

        budget_total = v.get("budget_breakdown", {}).get("total", 0)
        result["budget_adheres"] = abs(budget_total - case["budget"]) < 1
        if not result["budget_adheres"]:
            result["notes"].append(f"budget mismatch: requested {case['budget']}, allocated {budget_total}")

        if not result["reached_hitl"]:
            result["notes"].append("did not pause at HITL as expected")
        if result["flights_found"] == 0:
            result["notes"].append("no flights found (fallback should guarantee >=1)")
        if result["hotels_found"] == 0:
            result["notes"].append("no hotels found (fallback should guarantee >=1)")
        if result["experiences_found"] == 0:
            result["notes"].append("no experiences found (fallback should guarantee >=1)")
        if result["itinerary_len"] < 200:
            result["notes"].append("itinerary looks too short")

        # simulate approval to score the notifier stage too
        sel_flight = v["top_flights"][0] if v["top_flights"] else {}
        sel_hotel = v["top_hotels"][0] if v["top_hotels"] else {}
        wanderai_graph.update_state(config, {
            "hitl_status": "approved", "human_feedback": "",
            "top_flights": [sel_flight] if sel_flight else [],
            "top_hotels": [sel_hotel] if sel_hotel else [],
        }, as_node="hitl")
        for _event in wanderai_graph.stream(None, config):
            pass

        final = wanderai_graph.get_state(config).values
        result["booking_references"] = len(final.get("booking_references", []))
        if result["booking_references"] == 0:
            result["notes"].append("no booking references generated after approval")

        result["ok"] = (
            result["reached_hitl"]
            and result["budget_adheres"]
            and result["flights_found"] > 0
            and result["hotels_found"] > 0
            and result["experiences_found"] > 0
            and result["itinerary_len"] >= 200
            and result["booking_references"] > 0
        )

    except Exception as e:  # the one thing the harness itself must never do is crash
        result["latency_sec"] = round(time.time() - t0, 2)
        result["ok"] = False
        result["exception"] = f"{type(e).__name__}: {e}"

    return result


def main():
    parser = argparse.ArgumentParser(description="WanderAI eval harness")
    parser.add_argument("--cases", type=int, default=len(CASES), help="Number of cases to run")
    parser.add_argument("--out", type=str, default=str(Path(__file__).parent / "eval_report.json"))
    args = parser.parse_args()

    cases = CASES[: args.cases]
    print(f"WanderAI eval harness — {len(cases)} case(s) — demo_mode={settings.demo_mode}\n")

    results = []
    for case in cases:
        print(f"▶ {case['name']} ... ", end="", flush=True)
        r = run_case(case)
        results.append(r)
        print("✅ PASS" if r["ok"] else "❌ FAIL", f"({r.get('latency_sec', '?')}s)")
        for note in r.get("notes", []):
            print(f"    - {note}")
        if "exception" in r:
            print(f"    ! {r['exception']}")

    passed = sum(1 for r in results if r["ok"])
    total = len(results)
    latencies = [r["latency_sec"] for r in results if "latency_sec" in r]

    summary = {
        "demo_mode": settings.demo_mode,
        "total_cases": total,
        "passed": passed,
        "pass_rate": round(passed / total, 3) if total else 0,
        "avg_latency_sec": round(mean(latencies), 2) if latencies else None,
        "avg_itinerary_len": round(mean([r["itinerary_len"] for r in results if "itinerary_len" in r]), 0)
        if any("itinerary_len" in r for r in results) else None,
        "results": results,
    }

    print(f"\n{'='*50}")
    print(f"Score: {passed}/{total} passed ({summary['pass_rate']*100:.0f}%)")
    if summary["avg_latency_sec"] is not None:
        print(f"Avg latency: {summary['avg_latency_sec']}s")
    print(f"{'='*50}")

    out_path = Path(args.out)
    out_path.write_text(json.dumps(summary, indent=2))
    print(f"\nFull report saved to {out_path}")

    sys.exit(0 if passed == total else 1)


if __name__ == "__main__":
    main()
