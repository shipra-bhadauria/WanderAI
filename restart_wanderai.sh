#!/bin/bash
# One-shot clean restart for WanderAI — kills any stale backend/frontend
# processes on the known ports, then starts fresh ones.
set -e
cd "$(dirname "$0")"

echo "Stopping any old WanderAI processes..."
for port in 8501 8502 8503 8504 8505 8001; do
  pid=$(lsof -ti :$port || true)
  if [ -n "$pid" ]; then
    echo "  killing PID $pid on port $port"
    kill -9 $pid || true
  fi
done
sleep 1

echo "Ports now:"
lsof -i :8501 -i :8502 -i :8503 -i :8504 -i :8001 || echo "  (all clear)"

echo ""
echo "Starting backend (uvicorn on :8001) in background — logs: /tmp/wanderai_backend.log"
nohup uvicorn api.main:app --port 8001 --reload > /tmp/wanderai_backend.log 2>&1 &
echo "  backend PID: $!"
sleep 2

echo ""
echo "Starting frontend (streamlit) — this will open in your foreground terminal."
echo "Once it prints a URL, open it in a NEW INCOGNITO window."
streamlit run ui/app.py
