#!/usr/bin/env python3
"""
Run script for RAG + Web Search Chat API
"""

import os
import sys
import logging
from pathlib import Path

# Set up environment
sys.path.insert(0, str(Path(__file__).parent))

# Load environment variables if needed
from dotenv import load_dotenv
load_dotenv()

if __name__ == "__main__":
    import uvicorn
    
    # Configure logging
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )

    # Enable detailed logging for ChromaDB operations
    chromadb_logger = logging.getLogger('chromadb')
    chromadb_logger.setLevel(logging.DEBUG)

    # Enable detailed logging for our RAG agent
    rag_logger = logging.getLogger('agents.rag_web_agent')
    rag_logger.setLevel(logging.DEBUG)
    
    logger = logging.getLogger(__name__)
    logger.info("🚀 Starting ScienceBridge RAG + Web Search Chat API...")
    
    # Check for OpenAI API key
    if not os.getenv('OPENAI_API_KEY'):
        logger.warning("⚠️ OPENAI_API_KEY not found in environment variables")
    
    # Run the server
    uvicorn.run(
        "api.chat_endpoint:app",
        host="0.0.0.0",
        port=8001,
        reload=False,
        log_level="info"
    )
