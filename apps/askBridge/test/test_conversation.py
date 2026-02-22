#!/usr/bin/env python3
"""
Test Conversation Script
Demonstrates how the enhanced patent conversation works
"""

import os
import sys
import asyncio

# Load environment variables first
from load_env import load_environment
load_environment()

# Add the shared chromadb module to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '../../../shared/chromadb'))

async def test_patent_conversation():
    """Test the patent conversation functionality"""
    
    try:
        from client import ChromaDBManager
        from operations import ChromaDBOperations
        
        print("🧪 Testing Enhanced Patent Conversation")
        print("=" * 50)
        
        # Initialize ChromaDB
        print("🔧 Initializing ChromaDB...")
        manager = ChromaDBManager()
        operations = ChromaDBOperations(manager)
        
        # Search for a specific technology
        print("\n🔍 Searching for lipid nanoparticle technology...")
        results = operations.similarity_search(
            collection_name='technology_opportunities',
            query_text='lipid nanoparticles pharmaceutical drug delivery',
            n_results=3
        )
        
        if results:
            print(f"✅ Found {len(results)} relevant patents")
            
            # Show the first patent details
            first_result = results[0]
            metadata = first_result.get('metadata', {})
            
            print(f"\n📋 Patent Details:")
            print(f"   Title: {metadata.get('ip_title', 'Unknown')}")
            print(f"   University: {metadata.get('university', 'Unknown')}")
            print(f"   Sector: {metadata.get('main_sector', 'Unknown')}")
            print(f"   Relevance: {1 - first_result.get('distance', 0):.3f}")
            
            # Show content preview
            content = first_result.get('document', '')
            print(f"\n📄 Content Preview:")
            print(f"   {content[:300]}...")
            
            print(f"\n🎯 Now you can ask questions about this patent!")
            print(f"   • What are the key advantages?")
            print(f"   • How could this be commercialized?")
            print(f"   • What are the market applications?")
            print(f"   • What are the technical challenges?")
            
        else:
            print("❌ No patents found")
            
    except Exception as e:
        print(f"❌ Test failed: {e}")
        import traceback
        traceback.print_exc()

def main():
    """Main test function"""
    asyncio.run(test_patent_conversation())

if __name__ == "__main__":
    main()
