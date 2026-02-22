#!/usr/bin/env python3
"""
Test Setup Script for IP Chat App
Verifies ChromaDB connection and OpenAI setup
"""

import os
import sys
import asyncio

# Load environment variables first
from load_env import load_environment
load_environment()

# Add the shared chromadb module to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '../../../shared/chromadb'))

def test_chromadb_connection():
    """Test ChromaDB connection"""
    try:
        from client import ChromaDBManager
        from operations import ChromaDBOperations
        
        print("🔍 Testing ChromaDB connection...")
        
        # Initialize ChromaDB
        manager = ChromaDBManager()
        operations = ChromaDBOperations(manager)
        
        # Test collection access
        collection = manager.get_collection('technology_opportunities')
        print("✅ ChromaDB connection successful!")
        print(f"   Collection: {collection.name}")
        
        # Test simple search
        results = operations.similarity_search(
            collection_name='technology_opportunities',
            query_text='machine learning',
            n_results=2
        )
        
        if results and len(results) > 0:
            print(f"✅ Search test successful! Found {len(results)} results")
            print(f"   First result relevance: {results[0].get('distance', 'N/A')}")
        else:
            print("⚠️ Search test returned no results")
        
        return True
        
    except Exception as e:
        print(f"❌ ChromaDB test failed: {str(e)}")
        return False

def test_openai_setup():
    """Test OpenAI API setup"""
    try:
        import openai
        
        print("\n🤖 Testing OpenAI setup...")
        
        # Check API key
        api_key = os.getenv('OPENAI_API_KEY')
        if not api_key:
            print("❌ OPENAI_API_KEY not set in environment")
            return False
        
        print(f"✅ OpenAI API key found: {api_key[:8]}...")
        
        # Test OpenAI client initialization
        client = openai.OpenAI(
            api_key=api_key,
            base_url=os.getenv('OPENAI_BASE_URL', 'https://api.openai.com/v1')
        )
        
        print("✅ OpenAI client initialized successfully")
        return True
        
    except Exception as e:
        print(f"❌ OpenAI test failed: {str(e)}")
        return False

async def test_openai_api_call():
    """Test actual OpenAI API call"""
    try:
        import openai
        
        print("\n🚀 Testing OpenAI API call...")
        
        client = openai.OpenAI(
            api_key=os.getenv('OPENAI_API_KEY'),
            base_url=os.getenv('OPENAI_BASE_URL', 'https://api.openai.com/v1')
        )
        
        # Simple test call
        response = await asyncio.to_thread(
            client.chat.completions.create,
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": "Say 'Hello from OpenAI!'"}],
            max_tokens=50
        )
        
        ai_response = response.choices[0].message.content
        print(f"✅ OpenAI API call successful!")
        print(f"   Response: {ai_response}")
        
        return True
        
    except Exception as e:
        print(f"❌ OpenAI API call failed: {str(e)}")
        return False

def main():
    """Run all tests"""
    print("🧪 Running IP Chat App Setup Tests...")
    print("=" * 50)
    
    # Test ChromaDB
    chroma_success = test_chromadb_connection()
    
    # Test OpenAI setup
    openai_setup_success = test_openai_setup()
    
    # Test OpenAI API call
    openai_api_success = False
    if openai_setup_success:
        openai_api_success = asyncio.run(test_openai_api_call())
    
    # Summary
    print("\n" + "=" * 50)
    print("📊 Test Results Summary:")
    print(f"   ChromaDB Connection: {'✅ PASS' if chroma_success else '❌ FAIL'}")
    print(f"   OpenAI Setup: {'✅ PASS' if openai_setup_success else '❌ FAIL'}")
    print(f"   OpenAI API Call: {'✅ PASS' if openai_api_success else '❌ FAIL'}")
    
    if chroma_success and openai_setup_success and openai_api_success:
        print("\n🎉 All tests passed! The IP Chat App is ready to use.")
        print("   Run: python ip_chat_app.py")
    else:
        print("\n⚠️ Some tests failed. Please check the errors above.")
    
    print("=" * 50)

if __name__ == "__main__":
    main()
