#!/bin/bash
# Diagnostic script for DWH Assistant production debugging

echo "🔍 DWH Assistant Production Diagnostic"
echo "======================================"

# Test 1: Basic availability
echo "1. Testing basic availability..."
if curl -s "http://localhost:8090/" > /dev/null; then
    echo "✅ DWH Assistant is available"
else
    echo "❌ DWH Assistant is NOT available"
    exit 1
fi

# Test 2: List collections (should always work)
echo -e "\n2. Testing list collections..."
response=$(curl -s -X POST "http://localhost:8090/query" \
  -H "Content-Type: application/json" \
  -d '{"text": "What collections do we have in database?"}')
  
if echo "$response" | grep -q '"success":true'; then
    echo "✅ List collections works"
    collections_count=$(echo "$response" | grep -o '"name"' | wc -l)
    echo "   Found $collections_count collections"
else
    echo "❌ List collections failed"
    echo "   Response: $response"
fi

# Test 3: Collection info with explicit server
echo -e "\n3. Testing collection info with explicit server..."
response=$(curl -s -X POST "http://localhost:8090/query" \
  -H "Content-Type: application/json" \
  -d '{"text": "Information about dwh collection", "prefer_servers": ["qdrant_server"]}')
  
if echo "$response" | grep -q '"success":true'; then
    echo "✅ Collection info works with explicit server"
else
    echo "❌ Collection info failed"
    echo "   Response: $response"
fi

# Test 4: Text search with explicit server  
echo -e "\n4. Testing text search with explicit server..."
response=$(curl -s -X POST "http://localhost:8090/query" \
  -H "Content-Type: application/json" \
  -d '{"text": "Search for documents about CTR queries", "prefer_servers": ["qdrant_server"]}')
  
if echo "$response" | grep -q '"success":true'; then
    echo "✅ Text search works with explicit server"
    response_length=$(echo "$response" | jq -r '.response' | wc -c)
    echo "   Response length: $response_length characters"
else
    echo "❌ Text search failed"
    echo "   Response: ${response:0:200}..."
fi

# Test 5: MCP server direct test
echo -e "\n5. Testing MCP server direct connection..."
if curl -s "http://localhost:8083/mcp/" \
  -H "Accept: application/json, text/event-stream" > /dev/null; then
    echo "✅ MCP server is available"
else
    echo "❌ MCP server is NOT available"
fi

# Test 6: Configuration check
echo -e "\n6. Configuration check..."
if [ -f ".env" ]; then
    echo "✅ .env file exists"
    echo "   QDRANT_MCP_URL: $(grep QDRANT_MCP_URL .env || echo 'NOT SET')"
    echo "   QDRANT_COLLECTION_NAME: $(grep QDRANT_COLLECTION_NAME .env || echo 'NOT SET')"
    echo "   DEBUG_MODE: $(grep DEBUG_MODE .env || echo 'NOT SET')"
else
    echo "❌ .env file missing"
fi

echo -e "\n======================================"
echo "🎯 Summary:"
echo "- For reliable results, use: prefer_servers: [\"qdrant_server\"]"
echo "- Avoid empty strings in prefer_servers"  
echo "- Use explicit search terms like 'Search for...' or 'Find documents...'"
echo "======================================"
