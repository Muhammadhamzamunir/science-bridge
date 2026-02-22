#!/usr/bin/env python3
"""
Production Agent Configuration
Centralized configuration for the production-ready RAG agent
"""

import os
from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field
from enum import Enum

class LogLevel(str, Enum):
    """Logging levels"""
    DEBUG = "DEBUG"
    INFO = "INFO" 
    WARNING = "WARNING"
    ERROR = "ERROR"

class AgentConfig(BaseModel):
    """Production agent configuration"""
    
    # Model Configuration
    openai_model: str = Field(default="gpt-4o", description="OpenAI model to use (gpt-4o, gpt-4o-mini, or future models like gpt-5)")
    embedding_model: str = Field(default="sentence-transformers/all-MiniLM-L6-v2", description="Embedding model")
    
    # Search Configuration
    relevance_threshold: float = Field(default=2.0, description="Maximum distance for relevant results")
    specific_patent_threshold: float = Field(default=1.5, description="Threshold for specific patent requests")
    max_search_results: int = Field(default=8, description="Maximum results from similarity search")
    max_detailed_results: int = Field(default=3, description="Maximum detailed results to show")
    max_brief_results: int = Field(default=5, description="Maximum brief results to show")
    
    # Context Configuration
    context_boost_score: float = Field(default=0.2, description="Relevance boost for previously discussed patents")
    max_context_messages: int = Field(default=10, description="Maximum messages to load for context")
    max_recent_messages: int = Field(default=5, description="Maximum recent messages to use for context")
    topic_extraction_max_tokens: int = Field(default=50, description="Max tokens for topic extraction")
    
    # Content Processing
    chunk_size: int = Field(default=1000, description="Text chunk size for processing")
    chunk_overlap: int = Field(default=200, description="Text chunk overlap")
    max_content_preview: int = Field(default=800, description="Maximum content preview length")
    
    # Follow-up Suggestions
    max_follow_up_suggestions: int = Field(default=3, description="Maximum follow-up suggestions")
    
    # Database Configuration
    collection_name: str = Field(default="technology_opportunities", description="ChromaDB collection name")
    
    # Logging Configuration
    log_level: LogLevel = Field(default=LogLevel.INFO, description="Logging level")
    
    # Sector and Therapeutic Areas (configurable via environment)
    default_sectors: List[str] = Field(
        default=["Life Sciences", "Medical Devices"], 
        description="Default preferred sectors"
    )
    
    default_therapeutic_areas: List[str] = Field(
        default=["Oncology", "Cardiovascular", "Immunology"], 
        description="Default therapeutic areas"
    )
    
    # Detail Detection Keywords (configurable)
    detail_keywords: List[str] = Field(
        default=[
            "detail", "details", "tell me about", "information about", "describe", 
            "what is", "explain", "more about", "specifics", "abstract", "summary",
            "benefits of", "market application", "how does", "what does"
        ],
        description="Keywords that indicate detail requests"
    )
    
    specific_patent_patterns: List[str] = Field(
        default=[
            "give me details on", "details on this patent", "details about", 
            "information on", "tell me about", "describe this patent",
            "what is this patent", "explain this patent"
        ],
        description="Patterns that indicate specific patent requests"
    )
    
    # Topic Keywords for Extraction (configurable)
    topic_keywords: Dict[str, str] = Field(
        default={
            "cancer": "Cancer Research",
            "immunotherapy": "Immunotherapy", 
            "ai": "Artificial Intelligence",
            "artificial intelligence": "Artificial Intelligence",
            "machine learning": "Machine Learning",
            "drug": "Drug Development",
            "drug discovery": "Drug Discovery",
            "medical device": "Medical Devices",
            "biotechnology": "Biotechnology",
            "nanotechnology": "Nanotechnology",
            "gene therapy": "Gene Therapy",
            "cardiovascular": "Cardiovascular",
            "oncology": "Oncology",
            "neurology": "Neurology"
        },
        description="Keywords to topic mapping for extraction"
    )
    
    @classmethod
    def from_env(cls) -> "AgentConfig":
        """Create configuration from environment variables"""
        return cls(
            openai_model=os.getenv("AGENT_OPENAI_MODEL", "gpt-4o"),
            embedding_model=os.getenv("AGENT_EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2"),
            relevance_threshold=float(os.getenv("AGENT_RELEVANCE_THRESHOLD", "2.0")),
            specific_patent_threshold=float(os.getenv("AGENT_PATENT_THRESHOLD", "1.5")),
            max_search_results=int(os.getenv("AGENT_MAX_SEARCH_RESULTS", "8")),
            max_detailed_results=int(os.getenv("AGENT_MAX_DETAILED_RESULTS", "3")),
            max_brief_results=int(os.getenv("AGENT_MAX_BRIEF_RESULTS", "5")),
            context_boost_score=float(os.getenv("AGENT_CONTEXT_BOOST", "0.2")),
            max_context_messages=int(os.getenv("AGENT_MAX_CONTEXT_MESSAGES", "10")),
            max_recent_messages=int(os.getenv("AGENT_MAX_RECENT_MESSAGES", "5")),
            topic_extraction_max_tokens=int(os.getenv("AGENT_TOPIC_MAX_TOKENS", "50")),
            chunk_size=int(os.getenv("AGENT_CHUNK_SIZE", "1000")),
            chunk_overlap=int(os.getenv("AGENT_CHUNK_OVERLAP", "200")),
            max_content_preview=int(os.getenv("AGENT_MAX_CONTENT_PREVIEW", "800")),
            max_follow_up_suggestions=int(os.getenv("AGENT_MAX_FOLLOW_UPS", "3")),
            collection_name=os.getenv("AGENT_COLLECTION_NAME", "technology_opportunities"),
            log_level=LogLevel(os.getenv("AGENT_LOG_LEVEL", "INFO"))
        )

class UserPreferencesConfig(BaseModel):
    """User preferences configuration"""
    
    default_interaction_style: str = Field(default="detailed", description="Default interaction style")
    available_interaction_styles: List[str] = Field(
        default=["brief", "detailed", "technical"], 
        description="Available interaction styles"
    )
    max_recent_interests: int = Field(default=10, description="Maximum recent patent interests to track")
    preference_cache_ttl: int = Field(default=3600, description="User preference cache TTL in seconds")
    
    @classmethod
    def from_env(cls) -> "UserPreferencesConfig":
        """Create user preferences config from environment"""
        return cls(
            default_interaction_style=os.getenv("USER_DEFAULT_STYLE", "detailed"),
            max_recent_interests=int(os.getenv("USER_MAX_INTERESTS", "10")),
            preference_cache_ttl=int(os.getenv("USER_PREF_CACHE_TTL", "3600"))
        )

# Global configuration instances
agent_config = AgentConfig.from_env()
user_preferences_config = UserPreferencesConfig.from_env()

def get_agent_config() -> AgentConfig:
    """Get agent configuration"""
    return agent_config

def get_user_preferences_config() -> UserPreferencesConfig:
    """Get user preferences configuration"""  
    return user_preferences_config

def reload_config():
    """Reload configuration from environment"""
    global agent_config, user_preferences_config
    agent_config = AgentConfig.from_env()
    user_preferences_config = UserPreferencesConfig.from_env()