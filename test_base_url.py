#!/usr/bin/env python3
"""
Test BASE_URL_PREFIX functionality
"""

import os
import sys

# Add current directory to path
sys.path.insert(0, os.path.dirname(__file__))

def test_base_url_configuration():
    """Test BASE_URL_PREFIX configuration"""
    
    print("🧪 Testing BASE_URL_PREFIX functionality...")
    
    # Test without BASE_URL_PREFIX
    os.environ.pop('BASE_URL_PREFIX', None)
    
    # Import after clearing env var
    if 'gateway' in sys.modules:
        del sys.modules['gateway']
    
    from gateway import BASE_URL_PREFIX, api_route
    
    print(f"1. Without BASE_URL_PREFIX: '{BASE_URL_PREFIX}'")
    print(f"   Root route: {api_route('/')}")
    print(f"   Health route: {api_route('/health')}")
    
    # Test with BASE_URL_PREFIX
    os.environ['BASE_URL_PREFIX'] = '/dwh-assistant'
    
    # Reload module
    if 'gateway' in sys.modules:
        del sys.modules['gateway']
    
    from gateway import BASE_URL_PREFIX, api_route
    
    print(f"2. With BASE_URL_PREFIX='/dwh-assistant': '{BASE_URL_PREFIX}'")
    print(f"   Root route: {api_route('/')}")
    print(f"   Health route: {api_route('/health')}")
    print(f"   Query route: {api_route('/query')}")
    print(f"   Docs URL: {BASE_URL_PREFIX}/docs")
    print(f"   OpenAPI URL: {BASE_URL_PREFIX}/openapi.json")
    
    print("✅ BASE_URL_PREFIX functionality test completed!")

if __name__ == "__main__":
    test_base_url_configuration()
