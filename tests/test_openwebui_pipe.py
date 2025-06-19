#!/usr/bin/env python3
"""
Test script for OpenWebUI pipe integration with DWH Assistant
"""

import asyncio
import sys
import os

# Add parent directory to path to import the pipe from root
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from openwebui_fnc import Pipe

async def test_pipe():
    """Test the DWH Assistant pipe functionality"""
    print("🧪 Testing DWH Assistant OpenWebUI Pipe")
    print("=" * 50)
    
    # Create pipe instance
    pipe = Pipe()
    
    # Configure for testing (optional)
    pipe.valves.dwh_assistant_url = "http://localhost:8090/query"
    pipe.valves.request_timeout = 30
    pipe.valves.include_raw_data = False
    
    print(f"📡 DWH Assistant URL: {pipe.valves.dwh_assistant_url}")
    print(f"⏱️  Timeout: {pipe.valves.request_timeout}s")
    print(f"🔍 Include raw data: {pipe.valves.include_raw_data}")
    print()
    
    # Mock user and event emitter
    mock_user = {"id": "test_user", "name": "Test User"}
    
    async def mock_event_emitter(event):
        status = event.get("data", {})
        level = status.get("level", "info")
        description = status.get("description", "")
        done = status.get("done", False)
        
        status_icon = "✅" if done else "🔄"
        if level == "error":
            status_icon = "❌"
        elif level == "warning":
            status_icon = "⚠️"
            
        print(f"{status_icon} {description}")
    
    # Test messages
    test_cases = [
        "Jak nejrychleji vyhledat data v DWH?",
        "Jaké kolekce máme v databázi?",
        "Co je to clipboard v DWH?"
    ]
    
    for i, test_question in enumerate(test_cases, 1):
        print(f"\n🧪 Test {i}: {test_question}")
        print("-" * 40)
        
        # Create mock body
        body = {
            "messages": [
                {
                    "role": "user",
                    "content": test_question
                }
            ]
        }
        
        try:
            # Call the pipe
            result = await pipe.pipe(
                body=body,
                __user__=mock_user,
                __event_emitter__=mock_event_emitter
            )
            
            # The pipe should return the response string directly
            if isinstance(result, str):
                print(f"\n📝 Response length: {len(result)} characters")
                print(f"🔤 Response preview: {result[:200]}...")
                print("✅ Test completed successfully!")
            else:
                print(f"❌ Unexpected result type: {type(result)}")
                print(f"Result: {result}")
                
        except Exception as e:
            print(f"❌ Test failed: {str(e)}")
        
        print()
    
    print("🎯 All tests completed!")

if __name__ == "__main__":
    print("Starting OpenWebUI pipe test...")
    print("Make sure DWH Assistant is running on http://localhost:8090")
    print()
    
    try:
        asyncio.run(test_pipe())
    except KeyboardInterrupt:
        print("\n🛑 Test interrupted by user")
    except Exception as e:
        print(f"\n❌ Test error: {str(e)}")
