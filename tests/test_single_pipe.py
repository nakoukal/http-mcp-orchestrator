#!/usr/bin/env python3
"""
Quick test for OpenWebUI pipe
"""

import asyncio
import sys
import os

# Add parent directory to path to import the pipe from root
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from openwebui_fnc import Pipe

async def test_single():
    """Single pipe test"""
    print("🧪 Single OpenWebUI Pipe Test")
    
    pipe = Pipe()
    pipe.valves.dwh_assistant_url = "http://localhost:8090/query"
    pipe.valves.request_timeout = 30
    
    mock_user = {"id": "test_user", "name": "Test User"}
    
    async def mock_event_emitter(event):
        status = event.get("data", {})
        description = status.get("description", "")
        print(f"📊 {description}")
    
    body = {
        "messages": [
            {
                "role": "user",
                "content": "Jak funguje DWH?"
            }
        ]
    }
    
    try:
        print("🚀 Starting test...")
        result = await pipe.pipe(
            body=body,
            __user__=mock_user,
            __event_emitter__=mock_event_emitter
        )
        
        print(f"\n✅ Success! Response length: {len(result)} characters")
        print(f"📝 First 300 chars: {result[:300]}...")
        
    except Exception as e:
        print(f"❌ Error: {str(e)}")

if __name__ == "__main__":
    asyncio.run(test_single())
