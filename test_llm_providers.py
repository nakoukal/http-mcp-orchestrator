#!/usr/bin/env python3
"""
Test script for LLM provider functionality
"""

import os
import sys
import asyncio
import json

# Add current directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from gateway import create_ai_config, DWHAssistantOrchestrator


async def test_provider(provider_name: str, config_vars: dict):
    """Test a specific LLM provider configuration."""
    print(f"\n🧪 Testing {provider_name} provider...")
    
    # Set environment variables
    for key, value in config_vars.items():
        os.environ[key] = value
    
    try:
        # Create configuration
        config = create_ai_config()
        print(f"✅ Config created: {config.provider}, {config.model_name}")
        
        # Create orchestrator (don't initialize to avoid API calls)
        orchestrator = DWHAssistantOrchestrator(config)
        print(f"✅ Orchestrator created successfully")
        
        # Verify client initialization
        if hasattr(orchestrator, 'client'):
            print(f"✅ AI client initialized: {type(orchestrator.client).__name__}")
        
        return True
        
    except Exception as e:
        print(f"❌ Error testing {provider_name}: {e}")
        return False


async def main():
    """Run tests for all supported providers."""
    print("🚀 DWH Assistant LLM Provider Test Suite")
    print("=" * 50)
    
    test_results = {}
    
    # Test OpenAI provider
    openai_config = {
        'LLM_PROVIDER': 'openai',
        'OPENAI_API_KEY': 'sk-test-key-placeholder',
        'OPENAI_MODEL': 'gpt-4',
        'OPENAI_BASE_URL': 'https://api.openai.com/v1',
        'MAX_TOKENS': '2000',
        'TEMPERATURE': '0.7'
    }
    test_results['openai'] = await test_provider('OpenAI', openai_config)
    
    # Test Ollama provider
    ollama_config = {
        'LLM_PROVIDER': 'ollama',
        'OLLAMA_MODEL': 'llama2:7b',
        'OLLAMA_BASE_URL': 'http://localhost:11434/v1',
        'MAX_TOKENS': '4000',
        'TEMPERATURE': '0.3'
    }
    test_results['ollama'] = await test_provider('Ollama', ollama_config)
    
    # Test invalid provider
    invalid_config = {
        'LLM_PROVIDER': 'invalid_provider',
    }
    test_results['invalid'] = not await test_provider('Invalid', invalid_config)  # Should fail
    
    # Summary
    print(f"\n📊 Test Results Summary:")
    print("=" * 30)
    passed = sum(1 for result in test_results.values() if result)
    total = len(test_results)
    
    for provider, result in test_results.items():
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"{provider:15} {status}")
    
    print(f"\n🎯 Overall: {passed}/{total} tests passed")
    
    if passed == total:
        print("🎉 All tests passed! LLM provider system is working correctly.")
        return 0
    else:
        print("⚠️  Some tests failed. Check configuration.")
        return 1


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)
