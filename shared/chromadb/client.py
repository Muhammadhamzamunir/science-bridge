import chromadb
from typing import Optional, Union, Dict, Any, List
import logging
import os
from app_config import ChromaDBConfig
from exceptions import ChromaDBError

logger = logging.getLogger(__name__)

class ChromaDBManager:
    """Manages ChromaDB client connections and operations"""
    
    def __init__(self, config: Optional[ChromaDBConfig] = None):
        self.config = config or ChromaDBConfig.from_env()
        self._client = None
        self._collections_cache = {}
    
    @property
    def client(self):
        """Get or create ChromaDB client"""
        if self._client is None:
            
            try:
                # Determine client mode based on configuration
                # Use PersistentClient ONLY for true local development (localhost + empty path indicates HTTP mode)
                # In production/Docker, always use HttpClient to connect to ChromaDB server
                use_persistent = (
                    self.config.host == "localhost" 
                    and self.config.port == 8000 
                    and self.config.path  # Only use persistent if path is explicitly set
                    and os.path.exists(self.config.path)  # And path actually exists locally
                )
                
                if use_persistent:
                    # Use persistent client for local development only
                    logger.info(f"Using PersistentClient with path: {self.config.path}")
                    logger.info(f"⚠️  PersistentClient mode - suitable for local development only")
                    logger.warning(f"⚠️  Reset functionality is {'ENABLED' if self.config.allow_reset else 'DISABLED'}")
                    
                    self._client = chromadb.PersistentClient(
                        path=self.config.path,
                        settings=chromadb.Settings(allow_reset=self.config.allow_reset)
                    )
                else:
                    # Use HTTP client for remote connections (production/Docker)
                    logger.info(f"Using HttpClient for {self.config.host}:{self.config.port}")
                    logger.info(f"✅ HTTP Client mode - suitable for production with ChromaDB server")
                    logger.warning(f"⚠️  Reset functionality is {'ENABLED' if self.config.allow_reset else 'DISABLED'}")
                    
                    self._client = chromadb.HttpClient(
                        host=self.config.host,
                        port=self.config.port,
                        ssl=self.config.ssl,
                        headers={"Authorization": f"Bearer {self.config.auth_token}"} if self.config.auth_token else None,
                        settings=chromadb.Settings(allow_reset=self.config.allow_reset)
                    )
                    
                logger.info(f"ChromaDB client initialized successfully")
            except Exception as e:
                logger.error(f"Failed to initialize ChromaDB client: {e}")
                raise ChromaDBError(f"Client initialization failed: {e}")
        return self._client
    
    def get_collection(self, name: str, metadata: Optional[Dict[str, Any]] = None) -> chromadb.Collection:
        """Get or create a collection"""
        try:
            if name not in self._collections_cache:
                # ChromaDB requires non-empty metadata, so provide defaults if none given
                collection_metadata = metadata or {"description": f"Collection: {name}", "created_by": "ScienceBridge"}
                self._collections_cache[name] = self.client.get_or_create_collection(
                    name=name,
                    metadata=collection_metadata
                )
            return self._collections_cache[name]
        except Exception as e:
            logger.error(f"Failed to get/create collection '{name}': {e}")
            raise ChromaDBError(f"Collection operation failed: {e}")
    
    def list_collections(self) -> List[Dict[str, Any]]:
        """List all collections"""
        try:
            return self.client.list_collections()
        except Exception as e:
            logger.error(f"Failed to list collections: {e}")
            raise ChromaDBError(f"Failed to list collections: {e}")
    
    def delete_collection(self, name: str) -> bool:
        """Delete a collection"""
        try:
            self.client.delete_collection(name)
            if name in self._collections_cache:
                del self._collections_cache[name]
            logger.info(f"Collection '{name}' deleted successfully")
            return True
        except Exception as e:
            logger.error(f"Failed to delete collection '{name}': {e}")
            raise ChromaDBError(f"Failed to delete collection: {e}")
    
    def reset_database(self) -> bool:
        """Reset the entire database (use with caution!)"""
        try:
            self.client.reset()
            self._collections_cache.clear()
            logger.warning("ChromaDB database reset successfully")
            return True
        except Exception as e:
            logger.error(f"Failed to reset database: {e}")
            raise ChromaDBError(f"Database reset failed: {e}")
    
    def close(self):
        """Close the client connection"""
        if self._client:
            try:
                # Only call close() if the client has this method (PersistentClient has it, HttpClient doesn't)
                if hasattr(self._client, 'close'):
                    self._client.close()
                    logger.info("ChromaDB client connection closed")
                else:
                    logger.debug("ChromaDB client does not require explicit close (HttpClient)")
                self._client = None
                self._collections_cache.clear()
            except Exception as e:
                logger.error(f"Error closing client connection: {e}")

# Convenience functions for backward compatibility
def get_client(config: Optional[ChromaDBConfig] = None) -> ChromaDBManager:
    """Get a ChromaDB manager instance"""
    return ChromaDBManager(config)

def get_collection(name: str = "default", metadata: Optional[Dict[str, Any]] = None, config: Optional[ChromaDBConfig] = None) -> chromadb.Collection:
    """Get or create a collection (convenience function)"""
    manager = get_client(config)
    return manager.get_collection(name, metadata)
