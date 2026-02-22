#!/usr/bin/env python3
"""
MongoDB Data Processor
Handles MongoDB data extraction and processing
"""

import os
import logging
import re
from typing import List, Dict, Any
from dotenv import load_dotenv
import pymongo

# Load environment variables
load_dotenv('.env')

# Set up logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class MongoDBProcessor:
    """Handles MongoDB data extraction and processing"""
    
    def __init__(self):
        self.mongodb_uri = os.getenv('MONGODB_URI')
        self.client = None
        self.db = None
        self.collection = os.getenv('MONGODB_COLLECTION', 'ip_technologies_tagged')
        # URL pattern for filtering
        self.url_pattern = re.compile(
            r'http[s]?://(?:[a-zA-Z]|[0-9]|[$-_@.&+]|[!*\\(\\),]|(?:%[0-9a-fA-F][0-9a-fA-F]))+|'
            r'www\.(?:[a-zA-Z]|[0-9]|[$-_@.&+]|[!*\\(\\),]|(?:%[0-9a-fA-F][0-9a-fA-F]))+|'
            r'(?:[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?\.)+[a-zA-Z]{2,}(?:/[^\s]*)?',
            re.IGNORECASE
        )
        
    def connect(self, database_name: str = "test", collection_name: str | None = None):
        """Connect to MongoDB"""
        try:
            logger.info(f"🔌 Connecting to MongoDB database: {database_name}")
            self.client = pymongo.MongoClient(self.mongodb_uri)
            self.db = self.client[database_name]
            # Use provided collection_name or fall back to env var MONGODB_COLLECTION or default
            collection = collection_name or os.getenv('MONGODB_COLLECTION', 'ip_technologies_tagged')
            self.collection = self.db[collection]
            
            # Test connection
            self.client.admin.command('ping')
            logger.info("✅ MongoDB connection successful!")
            return True
            
        except Exception as e:
            logger.error(f"❌ MongoDB connection failed: {e}")
            return False
    
    def filter_urls_from_document(self, document: Dict[str, Any]) -> Dict[str, Any]:
        """Remove URL fields and URLs from text content in document"""
        # Create a copy to avoid modifying original
        filtered_doc = document.copy()
        
        # Remove URL fields from document
        url_fields = ['url', 'link', 'website', 'web_url', 'source_url', 'reference_url']
        for field in url_fields:
            if field in filtered_doc:
                del filtered_doc[field]
            if 'details' in filtered_doc and isinstance(filtered_doc['details'], dict):
                if field in filtered_doc['details']:
                    del filtered_doc['details'][field]
        
        # Filter URLs from text fields
        text_fields = ['title', 'abstract', 'summary', 'benefit', 'market_application']
        if 'details' in filtered_doc and isinstance(filtered_doc['details'], dict):
            for field in text_fields:
                if field in filtered_doc['details']:
                    if isinstance(filtered_doc['details'][field], str):
                        filtered_doc['details'][field] = self.url_pattern.sub('', filtered_doc['details'][field])
                        # Clean up extra whitespace
                        filtered_doc['details'][field] = re.sub(r'\s+', ' ', filtered_doc['details'][field]).strip()
                    elif isinstance(filtered_doc['details'][field], list):
                        # Handle list fields like summary
                        filtered_list = []
                        for item in filtered_doc['details'][field]:
                            if isinstance(item, str):
                                filtered_item = self.url_pattern.sub('', item)
                                filtered_item = re.sub(r'\s+', ' ', filtered_item).strip()
                                filtered_list.append(filtered_item)
                            else:
                                filtered_list.append(item)
                        filtered_doc['details'][field] = filtered_list
        
        return filtered_doc
    
    def get_sample_data(self, limit: int = 100) -> List[Dict[str, Any]]:
        """Get sample data from MongoDB collection with URL filtering"""
        try:
            logger.info(f"📊 Fetching {limit} documents from MongoDB...")
            documents = list(self.collection.find().limit(limit))
            logger.info(f"✅ Retrieved {len(documents)} documents")
            
            # Filter URLs from all documents
            filtered_documents = []
            urls_filtered_count = 0
            
            for doc in documents:
                filtered_doc = self.filter_urls_from_document(doc)
                if filtered_doc != doc:
                    urls_filtered_count += 1
                filtered_documents.append(filtered_doc)
            
            if urls_filtered_count > 0:
                logger.info(f"🔗 URLs filtered from {urls_filtered_count} documents")
            
            return filtered_documents
            
        except Exception as e:
            logger.error(f"❌ Failed to fetch data: {e}")
            return []
    
    def get_data_sorted_by_post_date(self, limit: int = 100, ascending: bool = False) -> List[Dict[str, Any]]:
        """
        Get data sorted by post date (uses details.normalized_date when available), with URL filtering.
        """
        try:
            order = pymongo.ASCENDING if ascending else pymongo.DESCENDING
            logger.info(f"📊 Fetching {limit} documents sorted by details.normalized_date ({'asc' if ascending else 'desc'})...")
            # Prefer normalized_date if present for consistent sorting; fallback ordering handled by Mongo
            cursor = self.collection.find().sort([("details.normalized_date", order)]).limit(limit)
            documents = list(cursor)
            logger.info(f"✅ Retrieved {len(documents)} documents (date-sorted)")
            
            filtered_documents = []
            urls_filtered_count = 0
            for doc in documents:
                filtered_doc = self.filter_urls_from_document(doc)
                if filtered_doc != doc:
                    urls_filtered_count += 1
                filtered_documents.append(filtered_doc)
            
            if urls_filtered_count > 0:
                logger.info(f"🔗 URLs filtered from {urls_filtered_count} documents")
            
            return filtered_documents
        except Exception as e:
            logger.error(f"❌ Failed to fetch date-sorted data: {e}")
            return []
    
    def close(self):
        """Close MongoDB connection"""
        if self.client:
            self.client.close()
            logger.info("🔌 MongoDB connection closed")
