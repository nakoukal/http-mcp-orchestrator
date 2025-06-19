#!/usr/bin/env python3
"""
Test AI odpovědi ze systému DWH Assistant
=========================================

Testuje kompletní workflow:
1. Dotaz uživatele (česky/anglicky)
2. Vektodové vyhledávání v Qdrant
3. AI zpracování odpovědi s OpenAI
4. Vrácení inteligentní odpovědi

Spuštění: python test_ai_response.py
"""

import asyncio
import sys
import os
import json
import logging
from typing import Dict, Any

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dotenv import load_dotenv
from gateway import DWHAssistantOrchestrator, QueryRequest

# Load environment
load_dotenv('../.env.local')
load_dotenv('../.env')

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


async def test_ai_enhanced_responses():
    """Test AI-enhanced responses from DWH Assistant."""
    
    logger.info("🤖 Testing AI-enhanced responses...")
    
    # Initialize orchestrator
    orchestrator = DWHAssistantOrchestrator()
    
    try:
        # Initialize
        success = await orchestrator.initialize()
        if not success:
            logger.error("❌ Failed to initialize orchestrator")
            return
        
        logger.info("✅ Orchestrator initialized")
        
        # Test queries
        test_queries = [
            {
                "query": "Jak se používá schránka v DWH systému?",
                "language": "Czech",
                "expected_topics": ["schránka", "clipboard", "DWH", "Unit-Clipboard", "filtry"]
            },
            {
                "query": "How to search for serial numbers in manufacturing data?",
                "language": "English", 
                "expected_topics": ["serial numbers", "traceability", "manufacturing", "search"]
            },
            {
                "query": "Najdi informace o exportu dat z DWH",
                "language": "Czech",
                "expected_topics": ["export", "data", "DWH", "dodací listy", "measurement"]
            }
        ]
        
        for i, test_case in enumerate(test_queries, 1):
            logger.info(f"\n🔍 Test {i}: {test_case['language']} query")
            logger.info(f"Query: '{test_case['query']}'")
            
            # Create request with AI enhancement
            request = QueryRequest(
                query=test_case["query"],
                include_raw_data=True  # Include raw data to see full process
            )
            
            # Process query
            result = await orchestrator.process_query(request)
            
            # Analyze results
            if result.get("success", False):
                logger.info("✅ Query processed successfully")
                
                # Check for AI-enhanced answer
                ai_answer = result.get("answer")
                if ai_answer:
                    logger.info("🤖 AI Answer:")
                    logger.info(f"   {ai_answer[:200]}..." if len(ai_answer) > 200 else f"   {ai_answer}")
                    
                    # Check if answer contains expected topics
                    answer_lower = ai_answer.lower()
                    found_topics = []
                    for topic in test_case["expected_topics"]:
                        if topic.lower() in answer_lower:
                            found_topics.append(topic)
                    
                    logger.info(f"📋 Found expected topics: {found_topics}")
                    logger.info(f"📊 Topic coverage: {len(found_topics)}/{len(test_case['expected_topics'])}")
                else:
                    logger.warning("⚠️ No AI answer found in response")
                
                # Show search metadata
                search_meta = result.get("search_metadata", {})
                logger.info(f"🔍 Search results: {result.get('results_found', 0)} from collection '{search_meta.get('collection', 'unknown')}'")
                
                # Show raw data summary if available
                raw_data = result.get("raw_data")
                if raw_data:
                    tool_result = raw_data.get("tool_result", {})
                    logger.info(f"🔧 Tool used: {tool_result.get('tool_used', 'unknown')}")
                    logger.info(f"🎯 Confidence: {tool_result.get('confidence', 0.0):.2f}")
                
            else:
                logger.error(f"❌ Query failed: {result.get('error', 'Unknown error')}")
            
            logger.info("---")
        
        logger.info("✅ AI response test completed")
        
    except Exception as e:
        logger.error(f"❌ Test failed: {e}")
    finally:
        # Cleanup
        await orchestrator.shutdown()


async def test_specific_dwh_query():
    """Test specific DWH-related query with detailed analysis."""
    
    logger.info("\n🎯 Testing specific DWH query with detailed analysis...")
    
    orchestrator = DWHAssistantOrchestrator()
    
    try:
        success = await orchestrator.initialize()
        if not success:
            logger.error("❌ Failed to initialize orchestrator")
            return
        
        # Specific DWH query
        query = "Jak mohu najít všechny výrobky, které prošly konkrétním procesem ve výrobě?"
        logger.info(f"🔍 Query: '{query}'")
        
        request = QueryRequest(
            query=query,
            include_raw_data=True
        )
        
        result = await orchestrator.process_query(request)
        
        if result.get("success", False):
            logger.info("✅ Query processed successfully")
            
            # Detailed analysis
            ai_answer = result.get("answer", "")
            logger.info("\n🤖 AI Answer:")
            logger.info("=" * 80)
            logger.info(ai_answer)
            logger.info("=" * 80)
            
            # Check answer quality
            quality_indicators = {
                "mentions_MES": "MES" in ai_answer,
                "mentions_Unit_by_Process": "Unit by Process" in ai_answer,
                "mentions_process": "proces" in ai_answer.lower(),
                "mentions_equipment": "zařízení" in ai_answer.lower() or "equipment" in ai_answer.lower(),
                "mentions_time_interval": "časov" in ai_answer.lower() or "interval" in ai_answer.lower(),
                "provides_steps": any(word in ai_answer for word in ["1.", "2.", "3.", "krok", "postup"]),
                "is_in_czech": len([word for word in ["jak", "který", "můžete", "proces", "výrobku"] if word in ai_answer.lower()]) > 2
            }
            
            logger.info("\n📊 Answer Quality Analysis:")
            for indicator, found in quality_indicators.items():
                status = "✅" if found else "❌"
                logger.info(f"   {status} {indicator}: {found}")
            
            quality_score = sum(quality_indicators.values()) / len(quality_indicators)
            logger.info(f"\n🎯 Overall Quality Score: {quality_score:.2f} ({quality_score*100:.0f}%)")
            
            # Show source documents
            raw_data = result.get("raw_data", {})
            formatted_results = raw_data.get("formatted_results", [])
            
            if formatted_results:
                logger.info(f"\n📚 Used {len(formatted_results)} source documents:")
                for i, doc in enumerate(formatted_results[:3], 1):  # Show top 3
                    logger.info(f"   {i}. {doc.get('document', 'Unknown')} (score: {doc.get('relevance_score', 0):.3f})")
            
        else:
            logger.error(f"❌ Query failed: {result.get('error', 'Unknown error')}")
        
    except Exception as e:
        logger.error(f"❌ Test failed: {e}")
    finally:
        await orchestrator.shutdown()


async def main():
    """Run all AI response tests."""
    
    logger.info("🚀 Starting AI Response Tests...")
    
    # Check environment
    if not os.getenv('OPENAI_API_KEY'):
        logger.error("❌ Missing OPENAI_API_KEY - AI responses will not work")
        return
    
    if not os.getenv('QDRANT_MCP_URL'):
        logger.error("❌ Missing QDRANT_MCP_URL - Vector search will not work")
        return
    
    logger.info("✅ Environment check passed")
    
    # Run tests
    await test_ai_enhanced_responses()
    await test_specific_dwh_query()
    
    logger.info("\n🎉 AI Response Tests completed!")


if __name__ == "__main__":
    asyncio.run(main())
