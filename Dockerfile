# ─────────────────────────────────────────────────────────────────────────────
# Dockerfile — New Relic Incident Log Snapshot Utility
# ─────────────────────────────────────────────────────────────────────────────
#
# Build:   docker build -t newrelic-snapshot-utility .
# Run:     docker run -p 8000:8000 --env-file .env newrelic-snapshot-utility
# ─────────────────────────────────────────────────────────────────────────────

# ─── Stage 1: Base Image ──────────────────────────────────────────────────────
# Use slim Python image — smaller, faster, more secure than full python:3.11
# Alpine would be even smaller but can have glibc compatibility issues with some deps
FROM python:3.11-slim

# ─── Metadata ────────────────────────────────────────────────────────────────
LABEL maintainer="DevOps Team <devops@yourcompany.com>"
LABEL description="New Relic Incident Log Snapshot Utility"
LABEL version="1.0.0"

# ─── Environment Variables ────────────────────────────────────────────────────
# Prevents Python from writing .pyc files → keeps container clean
ENV PYTHONDONTWRITEBYTECODE=1

# Prevents Python from buffering stdout/stderr → logs appear in Docker logs immediately
ENV PYTHONUNBUFFERED=1

# Tell FastAPI/Uvicorn which host/port to bind (can be overridden at runtime)
ENV HOST=0.0.0.0
ENV PORT=8000

# ─── Working Directory ────────────────────────────────────────────────────────
# All subsequent commands run relative to /app
WORKDIR /app

# ─── System Dependencies ──────────────────────────────────────────────────────
# Install only what's needed, then clean up apt cache to keep image small
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    && rm -rf /var/lib/apt/lists/*

# ─── Install Python Dependencies ──────────────────────────────────────────────
# Copy requirements FIRST (before the source code)
# Docker caches layers — if requirements.txt doesn't change, this layer is reused
# This dramatically speeds up rebuilds during development
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt

# ─── Copy Application Source ──────────────────────────────────────────────────
# Copy the rest of the application code
COPY app/ ./app/

# ─── Create Logs Directory ───────────────────────────────────────────────────
# Ensure logs directory exists at runtime (Python logging will also create it,
# but doing it here ensures correct permissions)
RUN mkdir -p logs

# ─── Expose Port ─────────────────────────────────────────────────────────────
# This is documentation — tells Docker which port the container listens on
# The actual port binding happens with -p 8000:8000 in docker run
EXPOSE 8000

# ─── Health Check ────────────────────────────────────────────────────────────
# Docker monitors this to determine container health
# Checks every 30s, waits 10s after start, fails after 3 consecutive failures
HEALTHCHECK --interval=30s --timeout=10s --start-period=10s --retries=3 \
    CMD curl -f http://localhost:${PORT}/health || exit 1

# ─── Startup Command ──────────────────────────────────────────────────────────
# Run Uvicorn (ASGI server) serving the FastAPI app
# --host and --port use environment variables set above
# --workers 1 is fine for single container; use Gunicorn + multiple workers in production
CMD uvicorn app.main:app --host ${HOST} --port ${PORT} --workers 1
