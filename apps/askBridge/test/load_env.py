#!/usr/bin/env python3
"""
Environment Loading Utility
Loads environment variables from the chromadb .env file
"""

import os
import sys
from pathlib import Path
from dotenv import load_dotenv

def load_environment():
    """Load environment variables from both chromadb and askBridge .env files"""
    
    current_dir = Path(__file__).parent
    
    # Load from chromadb .env file (for MongoDB)
    chromadb_env_path = current_dir / "../../../shared/chromadb/.env"
    if chromadb_env_path.exists():
        print(f"🔧 Loading MongoDB environment from: {chromadb_env_path}")
        load_dotenv(chromadb_env_path)
    else:
        print(f"❌ ChromaDB .env file not found at: {chromadb_env_path}")
    
    # Load from askBridge .env file (for OpenAI)
    askbridge_env_path = current_dir / "../.env"
    if askbridge_env_path.exists():
        print(f"🔧 Loading OpenAI environment from: {askbridge_env_path}")
        load_dotenv(askbridge_env_path)
    else:
        print(f"❌ AskBridge .env file not found at: {askbridge_env_path}")
    
    # Check if MongoDB URI is loaded
    mongodb_uri = os.getenv('MONGODB_URI')
    if mongodb_uri:
        print("✅ MongoDB URI loaded successfully")
    else:
        print("❌ MongoDB URI not found in .env file")
        
    # Check if OpenAI API key is loaded (note: it's OPEN_AI_API in the .env file)
    openai_api_key = os.getenv('OPEN_AI_API')
    if openai_api_key:
        print("✅ OpenAI API key loaded successfully")
        # Also set the standard OpenAI environment variable
        os.environ['OPENAI_API_KEY'] = openai_api_key
    else:
        print("⚠️  OpenAI API key not found - please add OPEN_AI_API to .env file")
        
    # Also check for any environment variables set in the current shell
    print(f"🔍 Current MongoDB URI: {os.getenv('MONGODB_URI', 'Not set')}")
    print(f"🔍 Current OpenAI API key: {os.getenv('OPENAI_API_KEY', 'Not set')}")

if __name__ == "__main__":
    load_environment()
