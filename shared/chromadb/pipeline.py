#!/usr/bin/env python3
"""
ScienceBridge Production Pipeline
Main production pipeline for processing MongoDB data with custom embeddings
"""

import os
import sys
import logging
from pathlib import Path
from datetime import datetime

# Add the current directory to Python path for local imports
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from enhanced_text_processor import EnhancedTextProcessor
from mongo_processor import MongoDBProcessor
from client import ChromaDBManager
from operations import ChromaDBOperations

# Set up logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class ScienceBridgePipeline:
    """Main ScienceBridge data processing pipeline"""
    
    def __init__(self, embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"):
        self.embedding_model = embedding_model
        self.text_processor = EnhancedTextProcessor(embedding_model=embedding_model)
        
    def process_mongodb_data(self, limit: int = 100, batch_size: int = 5000, sort_by_date: bool = False, ascending: bool = False):
        """
        Process MongoDB data and store in ChromaDB with custom embeddings
        
        Args:
            limit: Number of documents to process from MongoDB
            batch_size: Number of chunks to add to ChromaDB per batch (default: 5000)
                       For 10,000+ documents, consider using batch_size=5000 or smaller
            sort_by_date: If True, fetch documents sorted by details.normalized_date
            ascending: Sort ascending if True (oldest first), else descending (newest first)
        """
        logger.info("🚀 Starting ScienceBridge Data Processing Pipeline...\n")
        
        # Initialize ChromaDB
        logger.info("📋 Step 1: Initializing ChromaDB...")
        chroma_manager = ChromaDBManager()
        chroma_ops = ChromaDBOperations(chroma_manager)
        collection_name = "technology_opportunities"
        
        # Show embedding model info
        model_info = self.text_processor.get_embedding_model_info()
        logger.info(f"🔢 Embedding Model: {model_info['model_name']}")
        logger.info(f"📊 Status: {model_info['status']}")
        if model_info['dimension']:
            logger.info(f"📏 Dimension: {model_info['dimension']}")
        
        # Connect to MongoDB and get real data
        logger.info("📋 Step 2: Connecting to MongoDB and fetching data...")
        mongo_processor = MongoDBProcessor()
        if not mongo_processor.connect(collection_name="ip_technologies_v2"):
            logger.error("❌ Failed to connect to MongoDB. Exiting.")
            return False
        
        # Get real data from MongoDB
        if sort_by_date:
            documents = mongo_processor.get_data_sorted_by_post_date(limit=limit, ascending=ascending)
        else:
            documents = mongo_processor.get_sample_data(limit=limit)
        if not documents:
            logger.error("❌ No documents retrieved from MongoDB. Exiting.")
            mongo_processor.close()
            return False
        
        # Process documents with embeddings
        logger.info("📋 Step 3: Processing documents with custom embeddings...")
        all_chunks = []
        all_embeddings = []
        all_metadata = []
        
        for i, doc in enumerate(documents):
            logger.info(f"Processing document {i+1}/{len(documents)}: {doc.get('_id', 'N/A')}")
            
            # Process document with embeddings
            chunks, embeddings, metadata = self.text_processor.process_document_with_embeddings(doc)
            
            if chunks and embeddings:
                all_chunks.extend(chunks)
                all_embeddings.extend(embeddings)
                all_metadata.extend(metadata)
                
                logger.info(f"  ✅ Created {len(chunks)} chunks with {len(embeddings[0])}-dim embeddings")
            else:
                logger.warning(f"⚠️  No content processed for document {i+1}")
        
        if not all_chunks:
            logger.error("❌ No chunks created. Exiting.")
            mongo_processor.close()
            return False
        
        logger.info(f"📊 Total chunks created: {len(all_chunks)}")
        logger.info(f"🔢 Total embeddings generated: {len(all_embeddings)}")
        
        # Store in ChromaDB with custom embeddings
        logger.info("📋 Step 4: Storing data in ChromaDB with custom embeddings...")
        logger.info(f"📊 Batch size: {batch_size} chunks per batch")
        try:
            # Add documents to ChromaDB with custom embeddings (with automatic batching)
            chroma_ops.add_documents(
                collection_name=collection_name,
                documents=all_chunks,
                metadatas=all_metadata,
                embeddings=all_embeddings,
                batch_size=batch_size
            )
            
            logger.info("✅ Documents stored successfully in ChromaDB with custom embeddings")
            
            # Test search with custom embeddings
            logger.info("🔍 Testing search functionality with custom embeddings...")
            test_queries = [
                "machine learning artificial intelligence",
                "cancer immunotherapy treatment",
                "medical device innovation",
                "biotechnology research"
            ]
            
            for query in test_queries:
                logger.info(f"\n🔍 Testing search: {query}")
                results = chroma_ops.similarity_search(collection_name, query, n_results=3)
                
                if results:
                    logger.info(f"✅ Found {len(results)} results")
                    for i, result in enumerate(results):
                        doc_preview = result['document'][:100] + "..." if len(result['document']) > 100 else result['document']
                        distance = result['distance'] if result['distance'] is not None else "N/A"
                        metadata = result.get('metadata', {})
                        
                        logger.info(f"  {i+1}. Distance: {distance}")
                        logger.info(f"     IP: {metadata.get('ip_title', 'N/A')}")
                        logger.info(f"     University: {metadata.get('university', 'N/A')}")
                        logger.info(f"     Preview: {doc_preview}")
                else:
                    logger.warning(f"⚠️  No results found for: {query}")
            
            chroma_manager.close()
            success = True
            
        except Exception as e:
            logger.error(f"❌ ChromaDB operation failed: {e}")
            success = False
        
        # Cleanup MongoDB connection
        mongo_processor.close()
        
        if success:
            logger.info("🎉 ScienceBridge data processing pipeline completed successfully!")
            logger.info(f"📚 Stored {len(all_chunks)} chunks with custom embeddings")
            logger.info(f"🔢 Embedding dimension: {len(all_embeddings[0]) if all_embeddings else 'N/A'}")
            return True
        else:
            logger.error("❌ ScienceBridge data processing pipeline failed!")
            return False

def main():
    """Main function"""
    import argparse
    
    parser = argparse.ArgumentParser(description="ScienceBridge Data Processing Pipeline")
    parser.add_argument("--limit", type=int, default=100, help="Number of documents to process (default: 100)")
    parser.add_argument("--batch-size", type=int, default=5000, 
                       help="Number of chunks to add per batch to ChromaDB (default: 5000)")
    parser.add_argument("--embedding-model", type=str, default="sentence-transformers/all-MiniLM-L6-v2", 
                       help="Embedding model to use")
    
    args = parser.parse_args()
    
    # Initialize and run pipeline
    pipeline = ScienceBridgePipeline(embedding_model=args.embedding_model)
    success = pipeline.process_mongodb_data(limit=args.limit, batch_size=args.batch_size)
    
    if success:
        print("\n🎉 ScienceBridge Pipeline completed successfully!")
        print("🔢 Custom embeddings generated and stored!")
        print("🔍 Enhanced search quality available!")
        print("\n📚 Next steps:")
        print("   1. Process your full dataset")
        print("   2. Build search interfaces")
        print("   3. Scale up for production use")
    else:
        print("\n❌ ScienceBridge Pipeline failed!")

if __name__ == "__main__":
    main()
