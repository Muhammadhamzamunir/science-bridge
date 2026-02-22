#!/usr/bin/env python3
"""
Script to clear ChromaDB database and rerun the pipeline
"""

import os
import sys
import logging
from pathlib import Path

# Add the current directory to Python path for local imports
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from client import ChromaDBManager
from pipeline import ScienceBridgePipeline

# Set up logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def clear_database():
    """Clear the ChromaDB database"""
    logger.info("🗑️  Clearing ChromaDB database...")
    
    try:
        # Initialize ChromaDB manager
        chroma_manager = ChromaDBManager()
        
        # Reset the entire database
        success = chroma_manager.reset_database()
        
        if success:
            logger.info("✅ Database cleared successfully!")
        else:
            logger.error("❌ Failed to clear database!")
            return False
            
        # Close the connection
        chroma_manager.close()
        return True
        
    except Exception as e:
        logger.error(f"❌ Error clearing database: {e}")
        return False

def run_pipeline(limit=100, batch_size=5000, embedding_model="sentence-transformers/all-MiniLM-L6-v2"):
    """Run the ScienceBridge pipeline"""
    logger.info("🚀 Running ScienceBridge pipeline...")
    
    try:
        # Initialize and run pipeline
        pipeline = ScienceBridgePipeline(embedding_model=embedding_model)
        success = pipeline.process_mongodb_data(limit=limit, batch_size=batch_size)
        
        if success:
            logger.info("✅ Pipeline completed successfully!")
        else:
            logger.error("❌ Pipeline failed!")
            
        return success
        
    except Exception as e:
        logger.error(f"❌ Error running pipeline: {e}")
        return False

def main():
    """Main function"""
    import argparse
    
    parser = argparse.ArgumentParser(description="Clear ChromaDB and rerun ScienceBridge pipeline")
    parser.add_argument("--limit", type=int, default=100, help="Number of documents to process (default: 100)")
    parser.add_argument("--batch-size", type=int, default=5000, 
                       help="Number of chunks to add per batch to ChromaDB (default: 5000)")
    parser.add_argument("--embedding-model", type=str, default="sentence-transformers/all-MiniLM-L6-v2", 
                       help="Embedding model to use")
    parser.add_argument("--skip-clear", action="store_true", help="Skip clearing the database")
    
    args = parser.parse_args()
    
    logger.info("🎯 Starting ChromaDB clear and pipeline rerun process...")
    
    # Step 1: Clear database (unless skipped)
    if not args.skip_clear:
        if not clear_database():
            logger.error("❌ Failed to clear database. Exiting.")
            return False
    else:
        logger.info("⏭️  Skipping database clear (--skip-clear flag used)")
    
    # Step 2: Run pipeline
    if not run_pipeline(limit=args.limit, batch_size=args.batch_size, embedding_model=args.embedding_model):
        logger.error("❌ Pipeline failed. Exiting.")
        return False
    
    logger.info("🎉 Process completed successfully!")
    logger.info("📚 Your ChromaDB is now cleared and repopulated with fresh data!")
    
    return True

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)

