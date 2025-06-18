#!/bin/bash
# Stop and remove DWH Assistant container

set -e

echo "🛑 Stopping DWH Assistant container..."

# Stop container
echo "Stopping container..."
docker stop dwh-assistant 2>/dev/null || true

# Remove container
echo "Removing container..."
docker rm dwh-assistant 2>/dev/null || true

echo "✅ Container stopped and removed!"

# Show remaining containers
echo "Remaining containers:"
docker ps -a | grep dwh-assistant || echo "No DWH Assistant container running."
