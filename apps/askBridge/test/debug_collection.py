#!/usr/bin/env python3
"""
Debug Collection Script
Investigates what's in the ChromaDB collection and why search isn't working
"""

import os
import sys

# Load environment variables first
from load_env import load_environment
load_environment()

# Add the shared chromadb module to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '../../../shared/chromadb'))

def debug_collection():
    """Debug the ChromaDB collection"""
    
    try:
        from client import ChromaDBManager
        from operations import ChromaDBOperations
        
        print("🔍 Debugging ChromaDB Collection...")
        print("=" * 50)
        
        # Initialize ChromaDB
        manager = ChromaDBManager()
        operations = ChromaDBOperations(manager)
        
        # Get collection info
        collection_name = 'technology_opportunities'
        collection = manager.get_collection(collection_name)
        
        if collection is None:
            print(f"❌ Collection '{collection_name}' not found!")
            return
            
        print(f"✅ Collection '{collection_name}' found")
        
        # Get collection count
        try:
            count = collection.count()
            print(f"📊 Collection count: {count}")
        except Exception as e:
            print(f"⚠️  Could not get count: {e}")
        
        # List all collections
        print("\n📋 All collections:")
        collections = manager.list_collections()
        for col in collections:
            print(f"   - {col.name}")
        
        # Try to get some documents directly
        print("\n🔍 Trying to get documents directly...")
        try:
            # Get first few documents
            result = collection.get(limit=5)
            if result and result['documents']:
                print(f"✅ Found {len(result['documents'])} documents")
                for i, doc in enumerate(result['documents'][:3]):
                    print(f"   Document {i+1}: {doc[:100]}...")
            else:
                print("❌ No documents found in collection")
        except Exception as e:
            print(f"❌ Error getting documents: {e}")
        
        # Try a simple query
        print("\n🔍 Trying simple query...")
        try:
            result = operations.query_documents(
                collection_name=collection_name,
                query_texts=["technology"],
                n_results=5
            )
            if result and result.get('documents'):
                print(f"✅ Query successful: {len(result['documents'][0])} results")
            else:
                print("❌ Query returned no results")
        except Exception as e:
            print(f"❌ Query error: {e}")
            
        # Check if embeddings exist
        print("\n🔍 Checking embeddings...")
        try:
            result = collection.get(include=['embeddings'], limit=1)
            if result and result.get('embeddings') and result['embeddings'][0]:
                print(f"✅ Embeddings found: {len(result['embeddings'][0])} dimensions")
            else:
                print("❌ No embeddings found")
        except Exception as e:
            print(f"❌ Error checking embeddings: {e}")
            
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    debug_collection()
