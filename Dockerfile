# Dockerfile
# Builds ONE image that runs the whole app:
#   stage 1 builds the Next.js website into plain static files,
#   stage 2 installs the Python backend, copies those files in,
#   and starts uvicorn, which serves both the API and the website.

# ---------- Stage 1: build the frontend ----------
FROM node:22-slim AS frontend
WORKDIR /frontend
# Copy only the package files first, so Docker can reuse the installed
# packages when only the source code changes
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
# "next build" writes the static site into /frontend/out
RUN npm run build

# ---------- Stage 2: the Python backend ----------
FROM python:3.12-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app
# The backend serves frontend/out at "/" (see app/api.py)
COPY --from=frontend /frontend/out ./frontend/out

# Render tells us which port to use through the PORT variable.
# --proxy-headers: Render's proxy sends the real address and https in X-Forwarded-* headers,
# and the app uses them (the login cookie is Secure on https, the rate limits see the real visitor).
CMD ["sh", "-c", "uvicorn app.api:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips='*'"]
