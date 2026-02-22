class ChromaDBError(Exception):
    """Base exception for ChromaDB operations"""
    pass

class ChromaDBConnectionError(ChromaDBError):
    """Exception raised when connection to ChromaDB fails"""
    pass

class ChromaDBCollectionError(ChromaDBError):
    """Exception raised when collection operations fail"""
    pass

class ChromaDBQueryError(ChromaDBError):
    """Exception raised when query operations fail"""
    pass

class ChromaDBConfigError(ChromaDBError):
    """Exception raised when configuration is invalid"""
    pass
