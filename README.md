# 🌐 WanderAI — Autonomous Travel Planning Agent

> A production-grade multi-agent AI system that autonomously plans complete trips — flights, hotels, experiences, weather, visa info — and pauses for human approval before confirming anything.

![Python](https://img.shields.io/badge/Python-3.11-blue)
![LangGraph](https://img.shields.io/badge/LangGraph-Multi--Agent-purple)
![FastAPI](https://img.shields.io/badge/FastAPI-Backend-green)
![Streamlit](https://img.shields.io/badge/Streamlit-UI-red)
![Docker](https://img.shields.io/badge/Docker-Containerised-blue)
![License](https://img.shields.io/badge/License-MIT-yellow)

---

## 🎯 What it does

Tell WanderAI where you want to go and your budget. It autonomously:

1. Searches real flights via Aviationstack API
2. Finds hotels and experiences via Tavily Search
3. Fetches live weather forecasts via OpenWeather API
4. Gets live currency rates via ExchangeRate API
5. Checks visa requirements for Indian passport holders
6. Scores and ranks all options using a pandas weighted model
7. Generates a complete day-by-day itinerary using GPT-4o-mini
8. **Pauses for human approval** — nothing is booked until you confirm
9. User selects preferred flight, hotels and experiences step by step
10. Generates booking references after approval

---

## 🏗️ Architecture