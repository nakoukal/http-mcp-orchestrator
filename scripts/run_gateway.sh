#!/bin/bash
# Script for running DWH Assistant with logging

echo "Starting DWH Assistant..."
echo "========================"

# Create logs folder
mkdir -p ../logs

# Define log file
GATEWAY_LOG="../logs/dwh_assistant_production.log"

echo "$(date): Starting DWH Assistant in production mode" >> "$GATEWAY_LOG"

# Start assistant with logging
echo "DWH Assistant is starting - logs are saved to $GATEWAY_LOG"
echo "Use Ctrl+C to terminate"
echo ""

cd .. && python gateway.py 2>&1 | tee -a "$GATEWAY_LOG"