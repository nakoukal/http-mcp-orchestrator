#!/bin/bash
# Script for running DWH Assistant and performing manual tests

echo "Starting DWH Assistant and performing manual tests..."
echo "--------------------------------------------------"

# Path to Python interpreter in virtual environment
PYTHON_BIN="$PWD/../myenv/bin/python"

# Check if virtual environment exists
if [ ! -f "$PYTHON_BIN" ]; then
    echo "ERROR: Python interpreter not found at $PYTHON_BIN"
    echo "Is the virtual environment created and activated?"
    exit 1
fi

# Start DWH Assistant in background
echo "Starting DWH Assistant in background..."
cd .. && $PYTHON_BIN gateway.py &
GATEWAY_PID=$!

# Wait a few seconds for gateway to start
echo "Waiting 5 seconds for gateway to start..."
sleep 5

# Check if gateway is running
if ! ps -p $GATEWAY_PID > /dev/null; then
    echo "ERROR: Failed to start MCP Gateway."
    exit 1
fi

echo "MCP Gateway is running with PID: $GATEWAY_PID"
echo ""

# Run manual tests
echo "Running manual tests via HTTP API..."
$PYTHON_BIN tests/http_test_gateway_new.py

# Terminate gateway
echo ""
echo "Terminating MCP Gateway (PID: $GATEWAY_PID)..."
kill $GATEWAY_PID

echo "------------------------------------------------"
echo "Testing completed."
