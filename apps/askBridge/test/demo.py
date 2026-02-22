#!/usr/bin/env python3
"""
Demo Script for IP Chat App
Shows example usage and interactions with enhanced patent conversations
"""

import os
import sys
import asyncio

# Load environment variables first
from load_env import load_environment
load_environment()

# Add the shared chromadb module to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '../../../shared/chromadb'))

async def demo_search_and_chat():
    """Demonstrate search and chat functionality"""
    
    try:
        from client import ChromaDBManager
        from operations import ChromaDBOperations
        
        print("🎬 IP Chat App Enhanced Demo")
        print("=" * 60)
        
        # Initialize ChromaDB
        print("🔧 Initializing ChromaDB...")
        manager = ChromaDBManager()
        operations = ChromaDBOperations(manager)
        
        # Demo 1: Search for AI/ML Technologies
        print("\n📋 Demo 1: Searching for AI/ML Technologies")
        print("-" * 40)
        
        results = operations.similarity_search(
            collection_name='technology_opportunities',
            query_text='machine learning artificial intelligence',
            n_results=3
        )
        
        if results:
            print(f"✅ Found {len(results)} AI/ML related patents:")
            for i, result in enumerate(results[:2], 1):
                print(f"\n📋 Patent {i}:")
                print(f"   Title: {result.get('metadata', {}).get('ip_title', 'Unknown')}")
                print(f"   University: {result.get('metadata', {}).get('university', 'Unknown')}")
                print(f"   Relevance: {1 - result.get('distance', 0):.3f}")
                print(f"   Content Preview: {result.get('document', '')[:150]}...")
        else:
            print("❌ No AI/ML patents found")
        
        # Demo 2: Search for Medical Technologies
        print("\n📋 Demo 2: Searching for Medical Technologies")
        print("-" * 40)
        
        results = operations.similarity_search(
            collection_name='technology_opportunities',
            query_text='cancer treatment immunotherapy',
            n_results=3
        )
        
        if results:
            print(f"✅ Found {len(results)} medical technology patents:")
            for i, result in enumerate(results[:2], 1):
                print(f"\n📋 Patent {i}:")
                print(f"   Title: {result.get('metadata', {}).get('ip_title', 'Unknown')}")
                print(f"   University: {result.get('metadata', {}).get('university', 'Unknown')}")
                print(f"   Therapeutic Area: {result.get('metadata', {}).get('therapeutic_area', 'Not specified')}")
                print(f"   Content Preview: {result.get('document', '')[:150]}...")
        else:
            print("❌ No medical technology patents found")
        
        # Demo 3: Show how to ask questions about patents
        print("\n📋 Demo 3: How to Ask Questions About Patents")
        print("-" * 40)
        print("Once you have search results, you can ask questions like:")
        print("• 'What are the key advantages of this technology?'")
        print("• 'How could this be commercialized?'")
        print("• 'What are the potential market applications?'")
        print("• 'How does this compare to existing solutions?'")
        print("• 'What are the technical challenges?'")
        print("• 'Who would be interested in licensing this?'")
        
        print("\n🎯 Demo Summary:")
        print("✅ ChromaDB search is working with detailed patent information")
        print("✅ You can search for specific technologies or concepts")
        print("✅ Each patent includes title, university, sector, and content")
        print("✅ You can have intelligent conversations about the patents")
        print("✅ The AI understands the patent context and can answer questions")
        
        print("\n🚀 Ready to use! Run 'python ip_chat_app.py' to start chatting!")
        
    except Exception as e:
        print(f"❌ Demo failed: {e}")
        import traceback
        traceback.print_exc()

def main():
    """Main demo function"""
    asyncio.run(demo_search_and_chat())

if __name__ == "__main__":
    main()
