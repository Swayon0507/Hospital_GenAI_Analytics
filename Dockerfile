# Container for the Streamlit assistant (Hugging Face Spaces, Docker SDK).
# The warehouse lives in a hosted PostgreSQL; pass ASSISTANT_DATABASE_URL and the LLM key as secrets.
FROM python:3.12-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY config ./config
COPY src ./src
COPY app ./app
COPY knowledge ./knowledge
COPY data/docs ./data/docs

ENV PYTHONPATH=/app/src \
    RAG_BACKEND=bm25 \
    STREAMLIT_SERVER_HEADLESS=true

EXPOSE 7860
CMD ["streamlit", "run", "app/streamlit_app.py", "--server.port=7860", "--server.address=0.0.0.0"]
