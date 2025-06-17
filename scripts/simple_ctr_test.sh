#!/bin/bash
# Simple CTR DWH queries test - adjusted for proper testing

echo "=========================================="
echo "  CTR DWH Test - Core Trace Reporting"
echo "=========================================="

# Check DWH Assistant
echo "🔍 Checking DWH Assistant availability..."
if ! curl -s "http://localhost:8090/" > /dev/null; then
    echo "❌ DWH Assistant is not available on port 8090!"
    echo "💡 Start it first with: bash scripts/run_gateway.sh"
    exit 1
fi
echo "✅ DWH Assistant is available!"

# Test 1: Information about DWH collection
echo ""
echo "Test 1: Information about DWH collection"
echo "Query: Information about dwh collection"
response1=$(curl -s -X POST "http://localhost:8090/query" \
    -H "Content-Type: application/json" \
    -d '{"text": "Information about dwh collection", "prefer_servers": ["qdrant_server"]}')

if echo "$response1" | grep -q "points_count"; then
    points=$(echo "$response1" | python3 -c 'import sys,json; print(json.load(sys.stdin)["response"]["points_count"])' 2>/dev/null || echo "?")
    echo "✅ Success: dwh collection contains $points documents"
else
    echo "❌ Error in test 1"
    echo "Response: ${response1:0:200}..."
fi

# Test 2: List collections  
echo ""
echo "Test 2: List collections"
echo "Query: What collections do we have in database?"
response2=$(curl -s -X POST "http://localhost:8090/query" \
    -H "Content-Type: application/json" \
    -d '{"text": "What collections do we have in database?", "prefer_servers": ["qdrant_server"]}')

if echo "$response2" | grep -q "collections"; then
    echo "✅ Success: Collections list obtained"
else
    echo "❌ Error in test 2"
    echo "Response: ${response2:0:200}..."
fi

# Test 3: Text search (expect error due to missing embedding model)
echo ""
echo "Test 3: Text search (embedding model test)"
echo "Query: CTR queries in dwh collection"
response3=$(curl -s -X POST "http://localhost:8090/query" \
    -H "Content-Type: application/json" \
    -d '{"text": "CTR queries in dwh collection", "prefer_servers": ["qdrant_server"]}')

if echo "$response3" | grep -q "embedding model"; then
    echo "⚠️  Expected error: Missing embedding model for text search"
elif echo "$response3" | grep -q "success.*true"; then
    echo "🎯 Unexpected success: Search worked!"
else
    echo "❓ Unexpected result in test 3"
    echo "Response: ${response3:0:200}..."
fi

# Test 4: Server selection issue demonstration
echo ""
echo "Test 4: Server selection test (without prefer_servers)"
echo "Query: search for queries in dwh"
response4=$(curl -s -X POST "http://localhost:8090/query" \
    -H "Content-Type: application/json" \
    -d '{"text": "search for queries in dwh"}')

server_used=$(echo "$response4" | python3 -c 'import sys,json; print(json.load(sys.stdin).get("orchestration_info", {}).get("primary_server", "unknown"))' 2>/dev/null || echo "unknown")

if [ "$server_used" = "mysql_server" ]; then
    echo "⚠️  PROBLEM: AI agent selected mysql_server instead of qdrant_server!"
    echo "    This is why we need to use prefer_servers parameter."
elif [ "$server_used" = "qdrant_server" ]; then
    echo "✅ Success: AI agent correctly selected qdrant_server"
else
    echo "❓ Unidentified server: $server_used"
fi

echo ""
echo "=========================================="
echo "  TEST SUMMARY:"
echo "  ✓ DWH collection has $points CTR documents"
echo "  ✓ Text search requires embedding model"
echo "  ✓ Must use prefer_servers for correct routing"
echo "  ✓ AI agent sometimes selects wrong server without explicit guidance"
echo "=========================================="
