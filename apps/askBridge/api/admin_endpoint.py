#!/usr/bin/env python3
"""
Admin Endpoints for AskBridge
Track OpenAI token usage and conversation statistics
"""

from fastapi import HTTPException
from pydantic import BaseModel
from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta
import logging
from pymongo import MongoClient
from pymongo.collection import Collection
from pymongo.database import Database
from bson import ObjectId
import os
from dotenv import load_dotenv
import json

logger = logging.getLogger(__name__)

# Load environment variables
load_dotenv()

# MongoDB connection
class AdminService:
    def __init__(self):
        self.client: Optional[MongoClient] = None
        self.db: Optional[Database] = None
        self.conversations: Optional[Collection] = None
        self.messages: Optional[Collection] = None
        self.usage_stats: Optional[Collection] = None
        self._connect()
    
    def _connect(self):
        """Connect to MongoDB"""
        try:
            mongodb_uri = os.getenv('MONGODB_URI')
            if not mongodb_uri:
                logger.warning("MONGODB_URI not found in environment variables")
                return
            
            self.client = MongoClient(mongodb_uri)
            self.db = self.client.get_database('sciencebridge_conversations')
            
            # Get collections
            self.conversations = self.db.get_collection('conversations')
            self.messages = self.db.get_collection('messages')
            self.usage_stats = self.db.get_collection('usage_stats')
            
            # Create indexes for better performance
            self.usage_stats.create_index("timestamp")
            self.usage_stats.create_index("user_id")
            self.usage_stats.create_index("conversation_id")
            
            logger.info("Admin service connected to MongoDB")
            
        except Exception as e:
            logger.error(f"Failed to connect to MongoDB: {e}")
            raise
    
    async def get_conversation_stats(self, days: int = 30) -> Dict[str, Any]:
        """Get conversation statistics for the last N days"""
        try:
            start_date = datetime.now() - timedelta(days=days)
            
            # Total conversations
            total_conversations = self.conversations.count_documents({
                "created_at": {"$gte": start_date}
            })
            
            # Active conversations (with messages in last 7 days)
            active_cutoff = datetime.now() - timedelta(days=7)
            active_conversations = self.conversations.count_documents({
                "updated_at": {"$gte": active_cutoff}
            })
            
            # Total messages
            total_messages = self.messages.count_documents({
                "created_at": {"$gte": start_date}
            })
            
            # Messages by role
            user_messages = self.messages.count_documents({
                "role": "user",
                "created_at": {"$gte": start_date}
            })
            
            assistant_messages = self.messages.count_documents({
                "role": "assistant", 
                "created_at": {"$gte": start_date}
            })
            
            # Daily conversation counts
            daily_conversations = list(self.conversations.aggregate([
                {
                    "$match": {
                        "created_at": {"$gte": start_date}
                    }
                },
                {
                    "$group": {
                        "_id": {
                            "year": {"$year": "$created_at"},
                            "month": {"$month": "$created_at"},
                            "day": {"$dayOfMonth": "$created_at"}
                        },
                        "count": {"$sum": 1}
                    }
                },
                {
                    "$sort": {"_id": 1}
                }
            ]))
            
            return {
                "period_days": days,
                "total_conversations": total_conversations,
                "active_conversations": active_conversations,
                "total_messages": total_messages,
                "user_messages": user_messages,
                "assistant_messages": assistant_messages,
                "daily_conversations": daily_conversations
            }
            
        except Exception as e:
            logger.error(f"Error getting conversation stats: {e}")
            raise
    
    async def get_token_usage_stats(self, days: int = 30) -> Dict[str, Any]:
        """Get OpenAI token usage statistics"""
        try:
            start_date = datetime.now() - timedelta(days=days)
            
            # Get usage stats from messages
            usage_pipeline = [
                {
                    "$match": {
                        "created_at": {"$gte": start_date},
                        "metadata.usage": {"$exists": True}
                    }
                },
                {
                    "$group": {
                        "_id": None,
                        "total_prompt_tokens": {"$sum": "$metadata.usage.prompt_tokens"},
                        "total_completion_tokens": {"$sum": "$metadata.usage.completion_tokens"},
                        "total_tokens": {"$sum": "$metadata.usage.total_tokens"},
                        "total_cost": {"$sum": "$metadata.usage.cost"},
                        "message_count": {"$sum": 1}
                    }
                }
            ]
            
            usage_result = list(self.messages.aggregate(usage_pipeline))
            
            if usage_result:
                usage_data = usage_result[0]
                total_prompt_tokens = usage_data.get("total_prompt_tokens", 0)
                total_completion_tokens = usage_data.get("total_completion_tokens", 0)
                total_tokens = usage_data.get("total_tokens", 0)
                total_cost = usage_data.get("total_cost", 0)
                message_count = usage_data.get("message_count", 0)
            else:
                total_prompt_tokens = 0
                total_completion_tokens = 0
                total_tokens = 0
                total_cost = 0
                message_count = 0
            
            # Daily token usage
            daily_usage = list(self.messages.aggregate([
                {
                    "$match": {
                        "created_at": {"$gte": start_date},
                        "metadata.usage": {"$exists": True}
                    }
                },
                {
                    "$group": {
                        "_id": {
                            "year": {"$year": "$created_at"},
                            "month": {"$month": "$created_at"},
                            "day": {"$dayOfMonth": "$created_at"}
                        },
                        "prompt_tokens": {"$sum": "$metadata.usage.prompt_tokens"},
                        "completion_tokens": {"$sum": "$metadata.usage.completion_tokens"},
                        "total_tokens": {"$sum": "$metadata.usage.total_tokens"},
                        "cost": {"$sum": "$metadata.usage.cost"},
                        "messages": {"$sum": 1}
                    }
                },
                {
                    "$sort": {"_id": 1}
                }
            ]))
            
            # Top users by token usage
            top_users = list(self.messages.aggregate([
                {
                    "$match": {
                        "created_at": {"$gte": start_date},
                        "metadata.usage": {"$exists": True}
                    }
                },
                {
                    "$group": {
                        "_id": "$user_id",
                        "total_tokens": {"$sum": "$metadata.usage.total_tokens"},
                        "total_cost": {"$sum": "$metadata.usage.cost"},
                        "message_count": {"$sum": 1}
                    }
                },
                {
                    "$sort": {"total_tokens": -1}
                },
                {
                    "$limit": 10
                }
            ]))
            
            return {
                "period_days": days,
                "total_prompt_tokens": total_prompt_tokens,
                "total_completion_tokens": total_completion_tokens,
                "total_tokens": total_tokens,
                "total_cost": round(total_cost, 4),
                "message_count": message_count,
                "average_tokens_per_message": round(total_tokens / message_count, 2) if message_count > 0 else 0,
                "daily_usage": daily_usage,
                "top_users": top_users
            }
            
        except Exception as e:
            logger.error(f"Error getting token usage stats: {e}")
            raise
    
    async def get_user_stats(self, user_id: str, days: int = 30) -> Dict[str, Any]:
        """Get statistics for a specific user"""
        try:
            start_date = datetime.now() - timedelta(days=days)
            
            # User conversations
            user_conversations = self.conversations.count_documents({
                "user_id": user_id,
                "created_at": {"$gte": start_date}
            })
            
            # User messages
            user_messages = self.messages.count_documents({
                "user_id": user_id,
                "created_at": {"$gte": start_date}
            })
            
            # User token usage
            usage_pipeline = [
                {
                    "$match": {
                        "user_id": user_id,
                        "created_at": {"$gte": start_date},
                        "metadata.usage": {"$exists": True}
                    }
                },
                {
                    "$group": {
                        "_id": None,
                        "total_tokens": {"$sum": "$metadata.usage.total_tokens"},
                        "total_cost": {"$sum": "$metadata.usage.cost"},
                        "message_count": {"$sum": 1}
                    }
                }
            ]
            
            usage_result = list(self.messages.aggregate(usage_pipeline))
            
            if usage_result:
                usage_data = usage_result[0]
                total_tokens = usage_data.get("total_tokens", 0)
                total_cost = usage_data.get("total_cost", 0)
                message_count = usage_data.get("message_count", 0)
            else:
                total_tokens = 0
                total_cost = 0
                message_count = 0
            
            return {
                "user_id": user_id,
                "period_days": days,
                "conversations": user_conversations,
                "messages": user_messages,
                "total_tokens": total_tokens,
                "total_cost": round(total_cost, 4),
                "average_tokens_per_message": round(total_tokens / message_count, 2) if message_count > 0 else 0
            }
            
        except Exception as e:
            logger.error(f"Error getting user stats: {e}")
            raise
    
    async def get_system_health(self) -> Dict[str, Any]:
        """Get system health metrics"""
        try:
            # Recent activity (last hour)
            recent_cutoff = datetime.now() - timedelta(hours=1)
            recent_conversations = self.conversations.count_documents({
                "created_at": {"$gte": recent_cutoff}
            })
            
            recent_messages = self.messages.count_documents({
                "created_at": {"$gte": recent_cutoff}
            })
            
            # Database status
            db_stats = self.db.command("dbStats")
            
            return {
                "timestamp": datetime.now().isoformat(),
                "recent_activity": {
                    "conversations_last_hour": recent_conversations,
                    "messages_last_hour": recent_messages
                },
                "database": {
                    "collections": db_stats.get("collections", 0),
                    "data_size_mb": round(db_stats.get("dataSize", 0) / 1024 / 1024, 2),
                    "storage_size_mb": round(db_stats.get("storageSize", 0) / 1024 / 1024, 2)
                }
            }
            
        except Exception as e:
            logger.error(f"Error getting system health: {e}")
            raise

# Initialize admin service
admin_service = AdminService()

# Response models
class ConversationStatsResponse(BaseModel):
    period_days: int
    total_conversations: int
    active_conversations: int
    total_messages: int
    user_messages: int
    assistant_messages: int
    daily_conversations: List[Dict[str, Any]]

class TokenUsageResponse(BaseModel):
    period_days: int
    total_prompt_tokens: int
    total_completion_tokens: int
    total_tokens: int
    total_cost: float
    message_count: int
    average_tokens_per_message: float
    daily_usage: List[Dict[str, Any]]
    top_users: List[Dict[str, Any]]

class UserStatsResponse(BaseModel):
    user_id: str
    period_days: int
    conversations: int
    messages: int
    total_tokens: int
    total_cost: float
    average_tokens_per_message: float

class SystemHealthResponse(BaseModel):
    timestamp: str
    recent_activity: Dict[str, int]
    database: Dict[str, Any]

# Admin endpoints
async def get_conversation_stats(days: int = 30):
    """Get conversation statistics"""
    try:
        stats = await admin_service.get_conversation_stats(days)
        return ConversationStatsResponse(**stats)
    except Exception as e:
        logger.error(f"Error getting conversation stats: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get conversation stats: {str(e)}")

async def get_token_usage_stats(days: int = 30):
    """Get OpenAI token usage statistics"""
    try:
        stats = await admin_service.get_token_usage_stats(days)
        return TokenUsageResponse(**stats)
    except Exception as e:
        logger.error(f"Error getting token usage stats: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get token usage stats: {str(e)}")

async def get_user_stats(user_id: str, days: int = 30):
    """Get statistics for a specific user"""
    try:
        stats = await admin_service.get_user_stats(user_id, days)
        return UserStatsResponse(**stats)
    except Exception as e:
        logger.error(f"Error getting user stats: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get user stats: {str(e)}")

async def get_system_health():
    """Get system health metrics"""
    try:
        health = await admin_service.get_system_health()
        return SystemHealthResponse(**health)
    except Exception as e:
        logger.error(f"Error getting system health: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get system health: {str(e)}")

async def get_admin_dashboard(days: int = 30):
    """Get comprehensive admin dashboard data"""
    try:
        conversation_stats = await admin_service.get_conversation_stats(days)
        token_stats = await admin_service.get_token_usage_stats(days)
        system_health = await admin_service.get_system_health()
        
        return {
            "success": True,
            "data": {
                "conversation_stats": conversation_stats,
                "token_usage": token_stats,
                "system_health": system_health,
                "generated_at": datetime.now().isoformat()
            }
        }
    except Exception as e:
        logger.error(f"Error getting admin dashboard: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get admin dashboard: {str(e)}")
