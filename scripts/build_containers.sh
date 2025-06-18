#!/bin/bash
# Build DWH Assistant Docker container

set -e

echo "🐳 Building DWH Assistant container..."

# Build DWH Assistant only
echo "Building DWH Assistant..."
docker build -t dwh-assistant:latest .

echo "✅ Container built successfully!"

# Show image
docker images | grep dwh-assistant
