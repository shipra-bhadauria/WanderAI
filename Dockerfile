FROM python:3.11-slim

WORKDIR /app

# install system dependencies
RUN apt-get update && apt-get install -y \
    build-essential \
    curl \
    && rm -rf /var/lib/apt/lists/*

# upgrade pip first
RUN pip install --upgrade pip

COPY requirements.txt .

# install packages one by one to avoid conflicts
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8001 8501

CMD ["sh", "-c", "uvicorn api.main:app --host 0.0.0.0 --port 8001 & sleep 3 && streamlit run ui/app.py --server.port 8501 --server.address 0.0.0.0"]