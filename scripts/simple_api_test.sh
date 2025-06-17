#!/bin/bash
# Simple API test with readable output

echo "=========================================="
echo "  DWH Assistant API - Practical Examples"
echo "=========================================="

# Availability test
echo "🔍 Testing DWH Assistant availability..."
if curl -s http://localhost:8090/ > /dev/null; then
    echo "✅ DWH Assistant is available!"
else
    echo "❌ DWH Assistant is not available!"
    echo "💡 Start it first with: bash scripts/run_gateway.sh"
    exit 1
fi

echo ""
echo "===========================================" 
echo "  1. List all collections"
echo "==========================================="
echo "📤 Query: 'What collections do we have in database?'"
echo ""

curl -s -X POST "http://localhost:8090/query" \
  -H "Content-Type: application/json" \
  -d '{"text": "What collections do we have in database?"}' | \
  python3 -c "
import json, sys
try:
    data = json.load(sys.stdin)
    print('🔧 Server used:', ', '.join(data.get('orchestration_info', {}).get('servers_used', ['Unknown'])))
    print('📊 Number of collections:', str(data.get('response', '')).count('\"name\"'))
    print('📋 First collection:', json.loads(data.get('response', '{}'))['collections'][0]['name'] if 'collections' in json.loads(data.get('response', '{}')) else 'Not found')
except Exception as e:
    print('❌ Error:', str(e))
"

echo ""
echo "===========================================" 
echo "  2. Information about specific collection"
echo "==========================================="
echo "📤 Query: 'Information about vision collection'"
echo ""

curl -s -X POST "http://localhost:8090/query" \
  -H "Content-Type: application/json" \
  -d '{"text": "Information about vision collection"}' | \
  python3 -c "
import json, sys
try:
    data = json.load(sys.stdin)
    response_data = json.loads(data.get('response', '{}'))
    print('🔧 Server used:', ', '.join(data.get('orchestration_info', {}).get('servers_used', ['Unknown'])))
    print('📝 Collection name:', response_data.get('name', 'Unknown'))
    print('📊 Document count:', response_data.get('points_count', 0))
    print('✅ Status:', response_data.get('status', 'Unknown'))
except Exception as e:
    print('❌ Error:', str(e))
"

echo ""
echo "===========================================" 
echo "  3. Test with context"
echo "==========================================="
echo "📤 Query: 'How many documents do we have?' (with context)"
echo ""

curl -s -X POST "http://localhost:8090/query" \
  -H "Content-Type: application/json" \
  -d '{
    "text": "How many documents do we have?", 
    "context": {"domain": "data_warehouse", "user_type": "analyst"}
  }' | \
  python3 -c "
import json, sys
try:
    data = json.load(sys.stdin)
    print('🔧 Server used:', ', '.join(data.get('orchestration_info', {}).get('servers_used', ['Unknown'])))
    print('🎯 Success:', '✅' if data.get('success') else '❌')
    print('📊 Response type:', 'Collection list' if 'collections' in data.get('response', '') else 'Other')
except Exception as e:
    print('❌ Error:', str(e))
"

echo ""
echo "=========================================="
echo "🎯 Tests completed!"
echo "📁 Find logs in ../logs/gateway.log"
echo "📂 To start gateway: bash scripts/run_gateway.sh"
echo "=========================================="
