#!/usr/bin/env python3
"""
Conversation Model for AskBridge Chat History
"""

from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field
from bson import ObjectId

class ConversationMetadata(BaseModel):
    """Metadata for conversation tracking"""
    source: str = Field(default="rag", description="Source of information: rag, web, combined")
    total_messages: int = Field(default=0, description="Total number of messages in conversation")
    last_activity: datetime = Field(default_factory=datetime.utcnow, description="Last activity timestamp")

class Conversation(BaseModel):
    """Conversation model for storing chat history"""
    id: Optional[str] = Field(default=None, alias="_id")
    user_id: str = Field(..., description="User ID from main app")
    title: str = Field(..., description="Conversation title")
    summary: Optional[str] = Field(default=None, description="Conversation summary")
    is_active: bool = Field(default=True, description="Whether conversation is active")
    metadata: ConversationMetadata = Field(default_factory=ConversationMetadata)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    class Config:
        validate_by_name = True
        json_schema_extra = {
            "example": {
                "user_id": "507f1f77bcf86cd799439011",
                "title": "AI in Healthcare Discussion",
                "summary": "Discussion about machine learning applications in medical diagnosis",
                "metadata": {
                    "source": "rag",
                    "total_messages": 5,
                    "last_activity": "2024-01-01T12:00:00Z"
                }
            }
        }

class UsageData(BaseModel):
    """Token usage data for OpenAI API calls"""
    prompt_tokens: int = Field(default=0, description="Number of prompt tokens")
    completion_tokens: int = Field(default=0, description="Number of completion tokens")
    total_tokens: int = Field(default=0, description="Total number of tokens")
    cost: float = Field(default=0.0, description="Cost in USD")

class MessageMetadata(BaseModel):
    """Metadata for individual messages"""
    source: str = Field(default="rag", description="Source of response: rag, web, combined")
    tokens: int = Field(default=0, description="Number of tokens used (legacy field)")
    model: str = Field(default="gpt-4o-mini", description="AI model used")
    processing_time: float = Field(default=0.0, description="Processing time in milliseconds")
    usage: Optional[UsageData] = Field(default=None, description="Detailed token usage data")

class Message(BaseModel):
    """Message model for storing individual chat messages"""
    id: Optional[str] = Field(default=None, alias="_id")
    conversation_id: str = Field(..., description="Conversation ID")
    user_id: str = Field(..., description="User ID from main app")
    role: str = Field(..., description="Message role: user or assistant")
    content: str = Field(..., description="Message content")
    metadata: MessageMetadata = Field(default_factory=MessageMetadata)
    created_at: datetime = Field(default_factory=datetime.utcnow)

    class Config:
        validate_by_name = True
        json_schema_extra = {
            "example": {
                "conversation_id": "507f1f77bcf86cd799439012",
                "user_id": "507f1f77bcf86cd799439011",
                "role": "user",
                "content": "Tell me about AI in healthcare",
                "metadata": {
                    "source": "rag",
                    "tokens": 0,
                    "model": "gpt-4o-mini",
                    "processing_time": 0.0
                }
            }
        }
