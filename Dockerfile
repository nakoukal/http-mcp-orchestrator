FROM python:3.12-slim

LABEL name="DWH Assistant" \
      description="Intelligent Data Warehouse Assistant with MCP Protocol Support" \
      version="2.0.0" \
      maintainer="DWH Team"

# Set environment variables
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    curl \
    netcat-traditional \
    && rm -rf /var/lib/apt/lists/* \
    && apt-get clean

# Create non-root user for security
RUN groupadd -r dwh && useradd -r -g dwh -d /app -s /bin/bash dwh

# Copy requirements and install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY --chown=dwh:dwh . .

# Ensure logs directory has correct permissions
RUN mkdir -p logs && chown -R dwh:dwh logs && chmod 755 logs

# Switch to non-root user
USER dwh

# Expose port for the DWH Assistant API (fixed port)
EXPOSE 8090

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=30s --retries=3 \
    CMD curl -f http://localhost:8090/ || exit 1

# Run the DWH Assistant
CMD ["python", "gateway.py"]