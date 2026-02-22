import os
from typing import Optional
from dataclasses import dataclass

@dataclass
class ChromaDBConfig:
    """Configuration for ChromaDB client"""
    host: str = "localhost"
    port: int = 8000
    path: str = "./data"
    auth_token: Optional[str] = None
    ssl: bool = False
    timeout: int = 30
    max_retries: int = 3
    allow_reset: bool = False
    
    @classmethod
    def from_env(cls) -> "ChromaDBConfig":
        """Create configuration from environment variables
        Supports both CHROMA_* and CHROMADB_* prefixes for compatibility
        """
        return cls(
            host=os.getenv("CHROMA_HOST") or os.getenv("CHROMADB_HOST", "localhost"),
            port=int(os.getenv("CHROMA_PORT") or os.getenv("CHROMADB_PORT", "8000")),
            path=os.getenv("CHROMA_PATH") or os.getenv("CHROMADB_PATH", "./data"),
            auth_token=os.getenv("CHROMA_AUTH_TOKEN") or os.getenv("CHROMADB_AUTH_TOKEN"),
            ssl=(os.getenv("CHROMA_SSL") or os.getenv("CHROMADB_SSL", "false")).lower() == "true",
            timeout=int(os.getenv("CHROMA_TIMEOUT") or os.getenv("CHROMADB_TIMEOUT", "30")),
            max_retries=int(os.getenv("CHROMA_MAX_RETRIES") or os.getenv("CHROMADB_MAX_RETRIES", "3")),
            allow_reset=(os.getenv("CHROMA_ALLOW_RESET") or os.getenv("CHROMADB_ALLOW_RESET", "false")).lower() == "true"
        )
    
    def get_client_url(self) -> str:
        """Get the client URL for HTTP client"""
        protocol = "https" if self.ssl else "http"
        return f"{protocol}://{self.host}:{self.port}"
