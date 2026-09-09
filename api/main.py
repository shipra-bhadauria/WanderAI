# api/main.py
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, RedirectResponse
from loguru import logger
from config import settings
from api.routes import router

app = FastAPI(
    title="WanderAI",
    description="Autonomous Travel Planning & Booking Agent",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"]
)

app.include_router(router, prefix="/api/v1")


@app.get("/", include_in_schema=False)
async def root():
    return RedirectResponse(url="/docs")


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    """
    Last-resort safety net — an unexpected error anywhere in the app
    returns a clean JSON 500 instead of taking the server down or leaking
    a raw traceback to the client.
    """
    logger.error(f"Unhandled error on {request.method} {request.url.path}: {exc}")
    return JSONResponse(
        status_code=500,
        content={"detail": "Something went wrong on the server. Please try again."},
    )


if settings.demo_mode:
    logger.warning("Starting in DEMO MODE — no OPENAI_API_KEY configured. "
                    "Planner/optimiser/writer will use offline fallback logic.")

logger.info("WanderAI API started")
