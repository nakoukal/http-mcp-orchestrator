#!/bin/bash
# Script for running all tests

echo "Running tests for DWH Assistant..."
echo "-----------------------------------"

# Check if pytest is installed
if ! command -v pytest &> /dev/null; then
    echo "ERROR: pytest is not installed. Install it using: pip install pytest pytest-asyncio"
    exit 1
fi

# Change to project root and run tests
cd .. && pytest -xvs tests/

echo "-----------------------------------"
echo "All tests completed."
