"""
ScienceBridge ChromaDB Shared Module

This module provides a unified interface for ChromaDB operations across different projects.
It supports both local persistent and remote HTTP connections with proper error handling.

Usage:
    from shared.chromadb import ChromaDBManager, ChromaDBOperations
    
    # Initialize manager
    manager = ChromaDBManager()
    
    # Use operations
    ops = ChromaDBOperations(manager)
    results = ops.similarity_search("my_collection", "query text")
    
    # Or use convenience functions
    from shared.chromadb import get_client, get_collection
    client = get_client()
    collection = get_collection("my_collection")
"""

from .app_config import ChromaDBConfig
from .exceptions import (
    ChromaDBError,
    ChromaDBConnectionError,
    ChromaDBCollectionError,
    ChromaDBQueryError,
    ChromaDBConfigError
)

__version__ = "1.0.0"
__all__ = [
    "ChromaDBConfig",
    "ChromaDBError",
    "ChromaDBConnectionError",
    "ChromaDBCollectionError", 
    "ChromaDBQueryError",
    "ChromaDBConfigError"
]
