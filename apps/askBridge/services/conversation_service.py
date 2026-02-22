#!/usr/bin/env python3
"""
Conversation Service for AskBridge
Manages conversation history in MongoDB
"""

import os
import logging
from datetime import datetime
from typing import List, Dict, Any, Optional, Union
from pymongo import MongoClient
from pymongo.collection import Collection
from pymongo.database import Database
from bson import ObjectId
from dotenv import load_dotenv
import re

from models.conversation import Conversation, Message, ConversationMetadata, MessageMetadata

logger = logging.getLogger(__name__)

class ConversationService:
    """Service for managing conversations and messages"""
    
    def __init__(self):
        """Initialize MongoDB connection"""
        # Load environment variables
        load_dotenv()
        
        self.client: Optional[MongoClient] = None
        self.db: Optional[Database] = None
        self.conversations: Optional[Collection] = None
        self.messages: Optional[Collection] = None
        self._connect()
    
    def _connect(self):
        """Connect to MongoDB"""
        try:
            # Get MongoDB URI from environment
            mongodb_uri = os.getenv('MONGODB_URI')
            if not mongodb_uri:
                logger.warning("MONGODB_URI not found in environment variables")
                return
            
            # Connect to MongoDB
            self.client = MongoClient(mongodb_uri)
            # Use a specific database name for conversations
            self.db = self.client.get_database('sciencebridge_conversations')
            
            # Get collections
            self.conversations = self.db.get_collection('conversations')
            self.messages = self.db.get_collection('messages')
            
            # Create indexes
            self._create_indexes()
            
            logger.info("✅ Connected to MongoDB for conversation management")
            
        except Exception as e:
            logger.error(f"❌ Failed to connect to MongoDB: {e}")
            self.client = None
            self.db = None
    
    def _create_indexes(self):
        """Create database indexes for efficient queries"""
        try:
            if self.conversations is not None:
                # Indexes for conversations
                self.conversations.create_index([("user_id", 1), ("created_at", -1)])
                self.conversations.create_index([("user_id", 1), ("is_active", 1)])
                self.conversations.create_index([("updated_at", -1)])
            
            if self.messages is not None:
                # Indexes for messages
                self.messages.create_index([("conversation_id", 1), ("created_at", 1)])
                self.messages.create_index([("user_id", 1), ("created_at", -1)])
                self.messages.create_index([("conversation_id", 1), ("role", 1)])
                
            logger.info("✅ Database indexes created")
            
        except Exception as e:
            logger.error(f"❌ Failed to create indexes: {e}")
    
    def _safe_object_id(self, id_value: Union[str, ObjectId]) -> Optional[Union[ObjectId, str]]:
        """
        Safely convert a string ID to ObjectId or return as string for UUIDs.
        Handles both UUIDs and ObjectId strings.
        """
        if isinstance(id_value, ObjectId):
            return id_value
        
        if not isinstance(id_value, str):
            logger.warning(f"Invalid ID type: {type(id_value)}, expected str or ObjectId")
            return None
        
        # If it's already a valid ObjectId string (24 hex chars)
        if re.match(r'^[0-9a-fA-F]{24}$', id_value):
            try:
                return ObjectId(id_value)
            except Exception as e:
                logger.warning(f"Failed to convert ObjectId string: {id_value}, error: {e}")
                return None
        
        # If it's a UUID, we'll store it as a string in the _id field
        # MongoDB allows string _id fields
        uuid_pattern = r'^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$'
        if re.match(uuid_pattern, id_value):
            logger.info(f"✅ Recognized UUID format: {id_value}")
            return id_value  # Return as string for UUIDs
        
        logger.warning(f"❌ Invalid ID format: {id_value}, expected ObjectId (24 hex) or UUID (36 chars with hyphens)")
        logger.warning(f"   UUID pattern test: {bool(re.match(uuid_pattern, id_value))}")
        return None
    
    def is_connected(self) -> bool:
        """Check if MongoDB is connected"""
        return self.client is not None and self.db is not None
    
    async def get_conversation(self, conversation_id: str, user_id: str) -> Optional[Conversation]:
        """Get a specific conversation by ID"""
        try:
            if not self.is_connected():
                logger.error("MongoDB not connected")
                return None
            
            safe_id = self._safe_object_id(conversation_id)
            conversation = self.conversations.find_one({
                "_id": safe_id,
                "user_id": user_id,
                "is_active": True
            })
            
            if conversation:
                conversation["_id"] = str(conversation["_id"])
                return Conversation(**conversation)
            
            return None
            
        except Exception as e:
            logger.error(f"❌ Failed to get conversation: {e}")
            return None
    
    async def create_conversation(
        self, 
        user_id: str, 
        title: str, 
        summary: Optional[str] = None,
        conversation_id: Optional[str] = None
    ) -> Optional[Conversation]:
        """Create a new conversation"""
        try:
            if not self.is_connected():
                logger.error("MongoDB not connected")
                return None
            
            conversation_data = {
                "user_id": user_id,
                "title": title,
                "summary": summary,
                "is_active": True,
                "metadata": {
                    "source": "rag",
                    "total_messages": 0,
                    "last_activity": datetime.utcnow()
                },
                "created_at": datetime.utcnow(),
                "updated_at": datetime.utcnow()
            }
            
            # Use provided conversation_id if available, otherwise let MongoDB generate one
            if conversation_id:
                safe_id = self._safe_object_id(conversation_id)
                logger.info(f"🔧 Creating conversation with ID: {conversation_id}, safe_id: {safe_id}")
                if safe_id is None:
                    logger.error(f"Invalid conversation_id format: {conversation_id}")
                    return None
                conversation_data["_id"] = safe_id
                result = self.conversations.insert_one(conversation_data)
                conversation_data["_id"] = str(conversation_data["_id"])
                logger.info(f"✅ Inserted conversation with _id: {conversation_data['_id']}")
            else:
                result = self.conversations.insert_one(conversation_data)
                conversation_data["_id"] = str(result.inserted_id)
                logger.info(f"✅ Inserted conversation with generated _id: {conversation_data['_id']}")
            
            logger.info(f"✅ Created conversation: {title} for user {user_id}")
            return Conversation(**conversation_data)
            
        except Exception as e:
            logger.error(f"❌ Failed to create conversation: {e}")
            return None
    
    async def add_message(
        self,
        conversation_id: str,
        user_id: str,
        role: str,
        content: str,
        metadata: Optional[Dict[str, Any]] = None
    ) -> Optional[Message]:
        """Add a message to a conversation"""
        try:
            if not self.is_connected():
                logger.error("MongoDB not connected")
                return None
            
            # Verify conversation exists and belongs to user
            conversation = self.conversations.find_one({
                "_id": self._safe_object_id(conversation_id),
                "user_id": user_id,
                "is_active": True
            })
            
            if not conversation:
                logger.error(f"Conversation {conversation_id} not found or access denied")
                return None
            
            # Create message
            message_data = {
                "conversation_id": conversation_id,
                "user_id": user_id,
                "role": role,
                "content": content,
                "metadata": {
                    "source": metadata.get("source", "rag") if metadata else "rag",
                    "model": metadata.get("model", "gpt-4o-mini") if metadata else "gpt-4o-mini",
                    "processing_time": metadata.get("processing_time", 0.0) if metadata else 0.0,
                    "tokens": metadata.get("tokens", 0) if metadata else 0,  # Legacy field
                    # Store usage data in the format expected by admin endpoint
                    "usage": metadata.get("usage") if metadata and metadata.get("usage") else None
                },
                "created_at": datetime.utcnow()
            }
            
            result = self.messages.insert_one(message_data)
            message_data["_id"] = str(result.inserted_id)
            
            # Update conversation metadata
            self.conversations.update_one(
                {"_id": self._safe_object_id(conversation_id)},
                {
                    "$inc": {"metadata.total_messages": 1},
                    "$set": {
                        "metadata.last_activity": datetime.utcnow(),
                        "updated_at": datetime.utcnow()
                    }
                }
            )
            
            logger.info(f"✅ Added message to conversation {conversation_id}")
            return Message(**message_data)
            
        except Exception as e:
            logger.error(f"❌ Failed to add message: {e}")
            return None
    
    async def get_user_conversations(
        self, 
        user_id: str, 
        limit: int = 20, 
        offset: int = 0
    ) -> List[Conversation]:
        """Get all conversations for a user"""
        try:
            if not self.is_connected():
                logger.error("MongoDB not connected")
                return []
            
            cursor = self.conversations.find(
                {"user_id": user_id, "is_active": True}
            ).sort("updated_at", -1).skip(offset).limit(limit)
            
            conversations = []
            for doc in cursor:
                doc["_id"] = str(doc["_id"])
                conversations.append(Conversation(**doc))
            
            logger.info(f"✅ Retrieved {len(conversations)} conversations for user {user_id}")
            return conversations
            
        except Exception as e:
            logger.error(f"❌ Failed to get user conversations: {e}")
            return []
    
    async def get_conversation_messages(
        self,
        conversation_id: str,
        user_id: str,
        limit: int = 50,
        offset: int = 0
    ) -> List[Message]:
        """Get messages for a specific conversation"""
        try:
            if not self.is_connected():
                logger.error("MongoDB not connected")
                return []
            
            # Debug: Log the search parameters
            safe_id = self._safe_object_id(conversation_id)
            logger.info(f"🔍 Searching for conversation: ID={conversation_id}, safe_id={safe_id}, user_id={user_id}")
            
            # Verify conversation belongs to user
            conversation = self.conversations.find_one({
                "_id": safe_id,
                "user_id": user_id,
                "is_active": True
            })
            
            if not conversation:
                # Try to find the conversation without user_id filter to see if it exists
                conversation_any = self.conversations.find_one({"_id": safe_id})
                if conversation_any:
                    logger.warning(f"Conversation {conversation_id} exists but user_id mismatch. Found user_id: {conversation_any.get('user_id')}, requested: {user_id}")
                else:
                    logger.warning(f"Conversation {conversation_id} not found in database at all")
                    # Debug: List some conversations to see what's in the database
                    sample_conversations = list(self.conversations.find({}).limit(5))
                    logger.info(f"Sample conversations in database: {[str(c.get('_id')) for c in sample_conversations]}")
                logger.error(f"Conversation {conversation_id} not found or access denied")
                return []
            
            cursor = self.messages.find(
                {"conversation_id": conversation_id}
            ).sort("created_at", 1).skip(offset).limit(limit)
            
            messages = []
            for doc in cursor:
                doc["_id"] = str(doc["_id"])
                messages.append(Message(**doc))
            
            logger.info(f"✅ Retrieved {len(messages)} messages for conversation {conversation_id}")
            return messages
            
        except Exception as e:
            logger.error(f"❌ Failed to get conversation messages: {e}")
            return []
    
    async def update_conversation(
        self,
        conversation_id: str,
        user_id: str,
        updates: Dict[str, Any]
    ) -> Optional[Conversation]:
        """Update conversation title or summary"""
        try:
            if not self.is_connected():
                logger.error("MongoDB not connected")
                return None
            
            # Only allow updating title and summary
            allowed_updates = {}
            if "title" in updates:
                allowed_updates["title"] = updates["title"]
            if "summary" in updates:
                allowed_updates["summary"] = updates["summary"]
            
            if not allowed_updates:
                logger.warning("No valid updates provided")
                return None
            
            allowed_updates["updated_at"] = datetime.utcnow()
            
            result = self.conversations.find_one_and_update(
                {"_id": self._safe_object_id(conversation_id), "user_id": user_id, "is_active": True},
                {"$set": allowed_updates},
                return_document=True
            )
            
            if not result:
                logger.error(f"Conversation {conversation_id} not found or access denied")
                return None
            
            result["_id"] = str(result["_id"])
            logger.info(f"✅ Updated conversation {conversation_id}")
            return Conversation(**result)
            
        except Exception as e:
            logger.error(f"❌ Failed to update conversation: {e}")
            return None
    
    async def archive_conversation(
        self,
        conversation_id: str,
        user_id: str
    ) -> bool:
        """Archive a conversation (soft delete)"""
        try:
            if not self.is_connected():
                logger.error("MongoDB not connected")
                return False
            
            result = self.conversations.update_one(
                {"_id": self._safe_object_id(conversation_id), "user_id": user_id, "is_active": True},
                {"$set": {"is_active": False, "updated_at": datetime.utcnow()}}
            )
            
            if result.modified_count == 0:
                logger.error(f"Conversation {conversation_id} not found or access denied")
                return False
            
            logger.info(f"✅ Archived conversation {conversation_id}")
            return True
            
        except Exception as e:
            logger.error(f"❌ Failed to archive conversation: {e}")
            return False
    
    async def get_user_stats(self, user_id: str) -> Dict[str, Any]:
        """Get conversation statistics for a user"""
        try:
            if not self.is_connected():
                logger.error("MongoDB not connected")
                return {}
            
            total_conversations = self.conversations.count_documents({"user_id": user_id})
            active_conversations = self.conversations.count_documents({"user_id": user_id, "is_active": True})
            total_messages = self.messages.count_documents({"user_id": user_id})
            
            avg_messages = round(total_messages / total_conversations, 2) if total_conversations > 0 else 0
            
            stats = {
                "total_conversations": total_conversations,
                "total_messages": total_messages,
                "active_conversations": active_conversations,
                "average_messages_per_conversation": avg_messages
            }
            
            logger.info(f"✅ Retrieved stats for user {user_id}")
            return stats
            
        except Exception as e:
            logger.error(f"❌ Failed to get user stats: {e}")
            return {}
    
    def close(self):
        """Close MongoDB connection"""
        if self.client:
            self.client.close()
            logger.info("MongoDB connection closed")

# Global instance
conversation_service = ConversationService()
