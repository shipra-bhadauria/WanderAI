# 🌐 WanderAI — Autonomous Travel Planning Agent

> A multi-agent AI system that autonomously plans complete trips — flights, hotels, experiences, weather, visa info — and pauses for human approval before confirming anything. Runs end-to-end even without any API keys configured.

![Python](https://img.shields.io/badge/Python-3.11-blue)
![LangGraph](https://img.shields.io/badge/LangGraph-Multi--Agent-purple)
![FastAPI](https://img.shields.io/badge/FastAPI-Backend-green)
![Streamlit](https://img.shields.io/badge/Streamlit-UI-red)
![Docker](https://img.shields.io/badge/Docker-Containerised-blue)
![Tests](https://img.shields.io/badge/Tests-pytest-brightgreen)
![License](https://img.shields.io/badge/License-MIT-yellow)

---

## 🎯 What it does

Tell WanderAI where you want to go and your budget. It autonomously:

1. Parses your request into a structured plan (destination, dates, budget split, cities)
2. Searches real flights via the Aviationstack API
3. Finds hotels and experiences via Tavily Search
4. Fetches live weather forecasts via OpenWeather
5. Gets live currency rates via ExchangeRate API
6. Estimates airport-to-city transfer time via Geoapify
7. Checks visa requirements for Indian passport holders
8. Scores and ranks all options using a pandas weighted model
9. Generates a complete day-by-day itinerary
10. **Pauses for human approval** — nothing is booked until you confirm
11. You select your preferred flight, hotels and experiences step by step
12. Generates booking references after approval, and remembers the trip (RAG memory) for next time

## 🧪 Demo mode — works with zero API keys

Every external call — the LLM included — is optional. If a key is missing, invalid, or the provider is temporarily down, the affected tool falls back to realistic offline logic instead of raising:

| Without a key / on failure | Fallback behaviour |
|---|---|
| `OPENAI_API_KEY` | The planner uses a regex-based extractor tuned to the UI's own query format; the optimiser uses well-known hotel chains + a curated list of generic experiences; the writer assembles the itinerary from a markdown template built from the data actually gathered |
| `AVIATIONSTACK_API_KEY` | Realistic mock flights with route-based pricing and airline-specific multipliers |
| `TAVILY_API_KEY` | Hotels/experiences/visa search returns empty results, which the optimiser fills in with its own fallback |
| `OPENWEATHER_API_KEY` | Falls back to Tavily-searched typical monthly averages, then to a sensible static estimate |
| `GEOAPIFY_API_KEY` | Falls back to a ~30 min transfer estimate |
| ExchangeRate API unreachable | Falls back to an offline table of approximate rates *for the actual requested currency* (not a single hard-coded value) |

Call `GET /api/v1/health` to see whether the backend currently considers itself in demo mode — the Streamlit UI shows a banner when it is. Run [`eval/eval_harness.py`](eval/eval_harness.py) to see this path scored end-to-end.

---

## 🏗️ Architecture

```mermaid
flowchart LR
    U[Streamlit UI] -->|REST| API[FastAPI]
    API --> G[LangGraph pipeline]

    subgraph G[LangGraph pipeline]
        direction LR
        P[Planner] --> R[Researcher] --> O[Optimiser] --> W[Writer] --> H{HITL}
        H -->|approved| N[Notifier]
        H -->|revise| W
        H -->|replan| R
    end

    R --> T1[(Flights\nAviationstack)]
    R --> T2[(Hotels/Experiences\nTavily)]
    R --> T3[(Weather\nOpenWeather)]
    R --> T4[(Transfers\nGeoapify)]
    P --> T5[(Currency\nExchangeRate)]
    N --> M[(RAG memory\nChromaDB)]
    P -.reads.-> M
```

- **UI (`ui/`)** — Streamlit, calls the FastAPI backend over HTTP. A 7-step review flow (flights → hotels → experiences → weather → itinerary → visa → approve), a live booking simulation, and a confirmation screen that reads the server-generated booking references directly (never regenerates its own).
- **API (`api/`)** — FastAPI. `POST /plan` kicks the graph off in a `BackgroundTask` and returns immediately with `status: "processing"`; `GET /status/{id}` polls current state (`pipeline_status`: `processing` → `awaiting_approval`/`complete`, or `error`); `POST /approve` resumes the graph the same non-blocking way (approve / revise / replan). The six research sub-tasks in the researcher agent, and the two LLM calls in the optimiser agent, run concurrently via `ThreadPoolExecutor` rather than one after another.
- **Graph (`graph/`)** — the LangGraph `StateGraph` wiring the six agents together, with a `MemorySaver` checkpointer so the pipeline can pause at `hitl` and resume later.
- **Agents (`agents/`)** — planner, researcher, optimiser, writer, notifier. Each is a plain function `(TravelState) -> TravelState`; every external call is individually wrapped so one failing API never stops the others.
- **Tools (`tools/`)** — one thin wrapper per external API, each with its own offline fallback.
- **RAG (`rag/`)** — a small ChromaDB-backed memory of past trips, used to add a personalised note ("you've planned a similar trip before...") to future plans. Lazily initialised so a broken/unwritable data directory never crashes trip planning.

---

## 🚀 Running locally

```bash
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env            # optional — leave keys blank to run in demo mode

# terminal 1
uvicorn api.main:app --port 8001

# terminal 2
streamlit run ui/app.py --server.port 8501
```

Then open http://localhost:8501.

### Docker

```bash
docker compose up --build
```

Runs the API on `:8001` and the UI on `:8501` in one container. `chroma_db/` and `charts/` are mounted as volumes so trip memory and generated charts persist across restarts.

---

## ✅ Testing

```bash
pytest -v
```

The suite (`tests/`) is fully offline and deterministic — no API keys or network access required, ~20 tests in under 2 seconds. It exercises:

- the offline fallback logic in every agent (planner regex extraction, writer template, optimiser generic experiences, notifier nights calculation)
- the full LangGraph pipeline end-to-end, including the revise/replan HITL routing
- the FastAPI routes, including the fields the UI depends on and the global error handler

### Eval harness

```bash
python eval/eval_harness.py
```

Runs 5 realistic trip requests through the full pipeline (using live APIs if keys are configured, offline fallback otherwise) and scores each on: reaching the HITL pause, budget adherence, non-empty flights/hotels/experiences, itinerary length, and correct booking-reference generation after approval. Prints a scorecard and writes `eval/eval_report.json`.

---

## 📁 Project structure

```
agents/     planner, researcher, optimiser, writer, notifier
api/        FastAPI app, routes, request/response schemas
graph/      LangGraph state, node wiring, graph assembly
tools/      one wrapper per external API + offline fallbacks + geo lookup table
rag/        ChromaDB-backed trip memory (embeddings, retriever, vectorstore)
ui/         Streamlit app + shared UI components
eval/       eval harness script + generated report
tests/      pytest suite (agents, graph, api, eval harness)
```

---

## 🧰 Tech stack

LangGraph · LangChain · FastAPI · Streamlit · OpenAI · Aviationstack · OpenWeather · Geoapify · Tavily · ChromaDB · pandas · matplotlib · pytest

## 🚀 Deploy on Render

This repo includes a `render.yaml` (Render Blueprint) and a `Dockerfile` that
runs both the FastAPI backend and the Streamlit UI in one container.

1. Push this repo to GitHub (already done if you're reading this on GitHub).
2. On [render.com](https://render.com) → **New → Blueprint**, connect this
   repo. Render reads `render.yaml` and provisions a single Docker web
   service automatically.
3. In the service's **Environment** tab, add whichever API keys you have
   (`OPENAI_API_KEY`, `TAVILY_API_KEY`, `OPENWEATHER_API_KEY`,
   `GEOAPIFY_API_KEY`, `AVIATIONSTACK_API_KEY`) — all optional, every tool
   has an offline fallback (see *Demo mode* above), so the app runs fine
   with none of them set.
4. Deploy. Render builds the Dockerfile and starts both `uvicorn` (internal,
   port 8001) and `streamlit` (public, bound to Render's `$PORT`) inside the
   same container — no code changes needed between local Docker and Render.

Free-tier Render services spin down after inactivity and take ~30–60s to
wake back up on the next visit — normal for a demo/portfolio deployment.

## ⚠️ Known limitations

- Booking is fully simulated — no real payment or reservation is made; references are mock confirmations.
- `/plan` and `/approve` run the pipeline in an in-process `BackgroundTask`, which is enough to keep the UI responsive for a single-user demo; a production deployment would move this to a real task queue (Celery/RQ) so it survives process restarts and scales across workers.
- The RAG memory is per-machine (local ChromaDB directory) and not multi-tenant.

## License

MIT
