# DWH Assistant - Optimized Dockerfile
FROM python:3.12-slim

LABEL name="DWH Assistant" \
      description="Intelligent Data Warehouse Assistant with MCP Protocol Support" \
      version="2.0.0" \
      maintainer="DWH Team"

# Set environment variables
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PORT=8090

WORKDIR /app

# Install system dependencies in single layer
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    netcat-traditional \
    && rm -rf /var/lib/apt/lists/* \
    && apt-get clean

# Create non-root user for security
RUN groupadd -r dwh && useradd -r -g dwh -d /app -s /bin/bash dwh

# Copy and install Python dependencies (better caching)
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY --chown=dwh:dwh . .

# Create required directories
RUN mkdir -p logs && chown -R dwh:dwh logs && chmod 755 logs

# Switch to non-root user
USER dwh

# Expose port
EXPOSE ${PORT}

# Health check with variable port
HEALTHCHECK --interval=30s --timeout=10s --start-period=30s --retries=3 \
    CMD curl -f http://localhost:${PORT}/health || exit 1

# Default command
CMD ["python", "gateway.py"]
