# OLIGOBOT WebApp - Multi-stage Dockerfile
# Builds the PWA and serves it with nginx + FastAPI backend

# ==========================================
# Stage 1: Build Frontend Assets
# ==========================================
FROM node:20-alpine AS frontend-builder

WORKDIR /app/webapp

# Copy package files
COPY webapp/src/package*.json ./
COPY webapp/public/package*.json ./

# Install dependencies
RUN npm ci --only=production 2>/dev/null || npm install --only=production

# Copy source files
COPY webapp/src/ ./src/
COPY webapp/public/ ./public/

# Build production assets (minify CSS/JS if needed)
# For now, we just copy as-is since we use CDN for libraries
RUN mkdir -p /app/dist && \
    cp -r public/* /app/dist/ && \
    cp -r src/* /app/dist/ && \
    # Create a simple build manifest
    echo '{"version":"10.0.0-beta","buildTime":"'$(date -u +%Y-%m-%dT%H:%M:%SZ)'"}' > /app/dist/build-manifest.json


# ==========================================
# Stage 2: Python Backend
# ==========================================
FROM python:3.11-slim AS backend-builder

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    libpq-dev \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY requirements.txt .
COPY webapp/backend/requirements.txt ./webapp-backend-requirements.txt

RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt && \
    pip install --no-cache-dir -r webapp-backend-requirements.txt


# ==========================================
# Stage 3: Production Image
# ==========================================
FROM python:3.11-slim AS production

# Install runtime dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    nginx \
    curl \
    supervisor \
    && rm -rf /var/lib/apt/lists/*

# Create non-root user
RUN groupadd -r oligobot && useradd -r -g oligobot oligobot

# Set working directory
WORKDIR /app

# Copy Python dependencies from builder
COPY --from=backend-builder /usr/local/lib/python3.11/site-packages /usr/local/lib/python3.11/site-packages
COPY --from=backend-builder /usr/local/bin /usr/local/bin

# Copy application code
COPY --chown=oligobot:oligobot . /app

# Copy built frontend assets
COPY --from=frontend-builder --chown=oligobot:oligobot /app/dist /app/webapp/public

# Copy nginx configuration
COPY webapp/nginx.conf /etc/nginx/nginx.conf
COPY webapp/nginx.webapp.conf /etc/nginx/sites-enabled/webapp

# Copy supervisor configuration
COPY webapp/supervisord.conf /etc/supervisor/conf.d/supervisord.conf

# Create necessary directories
RUN mkdir -p /var/log/nginx /var/log/supervisor /app/data /app/cache && \
    chown -R oligobot:oligobot /var/log/nginx /var/log/supervisor /app/data /app/cache

# Switch to non-root user
USER oligobot

# Expose ports
EXPOSE 8000 80

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=40s --retries=3 \
    CMD curl -f http://localhost:8000/api/v1/health || exit 1

# Start supervisor (manages nginx + FastAPI)
CMD ["/usr/bin/supervisord", "-c", "/etc/supervisor/conf.d/supervisord.conf"]


# ==========================================
# Development Stage (optional)
# ==========================================
FROM production AS development

USER root

# Install development tools
RUN apt-get update && apt-get install -y --no-install-recommends \
    vim \
    git \
    && rm -rf /var/lib/apt/lists/*

# Install Python dev dependencies
RUN pip install --no-cache-dir \
    pytest \
    pytest-asyncio \
    httpx \
    black \
    isort \
    mypy

USER oligobot

# Override command for development
CMD ["python", "-m", "uvicorn", "webapp.backend.main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]