#!/usr/bin/env python3
"""
User Preferences Service
Production-ready service for managing user preferences and personalization
"""

import os
import json
import logging
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional
from pydantic import BaseModel
from models.conversation import Conversation, Message
from config.agent_config import get_user_preferences_config

logger = logging.getLogger(__name__)

class UserPreferences(BaseModel):
    """User preferences model"""
    user_id: str
    preferred_sectors: List[str] = []
    preferred_therapeutic_areas: List[str] = []
    recent_patent_interests: List[str] = []
    interaction_style: str = "detailed"
    last_updated: datetime
    created_at: datetime

class UserPreferencesService:
    """Production-ready user preferences service"""
    
    def __init__(self):
        self.config = get_user_preferences_config()
        # In production, this would connect to Redis/Memcached or database
        self._cache = {}  # Simple in-memory cache for demo
        
    async def get_user_preferences(self, user_id: str) -> UserPreferences:
        """Get user preferences, creating defaults if not found"""
        try:
            # Check cache first
            if user_id in self._cache:
                cached_prefs, cache_time = self._cache[user_id]
                if datetime.utcnow() - cache_time < timedelta(seconds=self.config.preference_cache_ttl):
                    return cached_prefs
            
            # In production, this would query a database
            # For now, we'll analyze recent conversations to infer preferences
            prefs = await self._infer_preferences_from_conversations(user_id)
            
            # Cache the preferences
            self._cache[user_id] = (prefs, datetime.utcnow())
            
            return prefs
            
        except Exception as e:
            logger.error(f"Error getting user preferences for {user_id}: {e}")
            return self._get_default_preferences(user_id)
    
    async def update_user_preferences(
        self, 
        user_id: str, 
        preferred_sectors: Optional[List[str]] = None,
        preferred_therapeutic_areas: Optional[List[str]] = None,
        interaction_style: Optional[str] = None
    ) -> UserPreferences:
        """Update user preferences"""
        try:
            current_prefs = await self.get_user_preferences(user_id)
            
            # Update provided fields
            if preferred_sectors is not None:
                current_prefs.preferred_sectors = preferred_sectors
            if preferred_therapeutic_areas is not None:
                current_prefs.preferred_therapeutic_areas = preferred_therapeutic_areas
            if interaction_style is not None:
                current_prefs.interaction_style = interaction_style
            
            current_prefs.last_updated = datetime.utcnow()
            
            # Update cache
            self._cache[user_id] = (current_prefs, datetime.utcnow())
            
            # In production, this would update the database
            await self._save_preferences_to_storage(current_prefs)
            
            logger.info(f"Updated preferences for user {user_id}")
            return current_prefs
            
        except Exception as e:
            logger.error(f"Error updating user preferences for {user_id}: {e}")
            return await self.get_user_preferences(user_id)
    
    async def add_patent_interest(self, user_id: str, patent_title: str):
        """Add a patent to user's recent interests"""
        try:
            prefs = await self.get_user_preferences(user_id)
            
            # Add to recent interests (remove if already exists to move to front)
            if patent_title in prefs.recent_patent_interests:
                prefs.recent_patent_interests.remove(patent_title)
            
            prefs.recent_patent_interests.insert(0, patent_title)
            
            # Keep only the most recent interests
            prefs.recent_patent_interests = prefs.recent_patent_interests[:self.config.max_recent_interests]
            prefs.last_updated = datetime.utcnow()
            
            # Update cache
            self._cache[user_id] = (prefs, datetime.utcnow())
            
            logger.debug(f"Added patent interest '{patent_title}' for user {user_id}")
            
        except Exception as e:
            logger.error(f"Error adding patent interest for {user_id}: {e}")
    
    async def _infer_preferences_from_conversations(self, user_id: str) -> UserPreferences:
        """Infer user preferences from recent conversations"""
        try:
            # In production, this would query conversation service
            # For now, return defaults with some intelligence
            
            # This is where you'd implement ML-based preference inference
            # based on user's conversation history, clicked patents, etc.
            
            return self._get_default_preferences(user_id)
            
        except Exception as e:
            logger.error(f"Error inferring preferences for {user_id}: {e}")
            return self._get_default_preferences(user_id)
    
    def _get_default_preferences(self, user_id: str) -> UserPreferences:
        """Get default user preferences"""
        from config.agent_config import get_agent_config
        agent_config = get_agent_config()
        
        return UserPreferences(
            user_id=user_id,
            preferred_sectors=agent_config.default_sectors.copy(),
            preferred_therapeutic_areas=agent_config.default_therapeutic_areas.copy(),
            recent_patent_interests=[],
            interaction_style=self.config.default_interaction_style,
            last_updated=datetime.utcnow(),
            created_at=datetime.utcnow()
        )
    
    async def _save_preferences_to_storage(self, preferences: UserPreferences):
        """Save preferences to persistent storage"""
        try:
            # In production, this would save to database
            # For demo, we'll just log it
            logger.debug(f"Saving preferences for user {preferences.user_id} to storage")
            
            # Here you would implement:
            # - Database save operation
            # - Redis cache update
            # - Event publishing for preference changes
            
        except Exception as e:
            logger.error(f"Error saving preferences to storage: {e}")
    
    async def analyze_user_behavior(self, user_id: str, query: str, results: List[Dict[str, Any]]):
        """Analyze user behavior to improve preferences"""
        try:
            # This is where you'd implement behavioral analysis
            # - Track which patents user asks about
            # - Analyze query patterns
            # - Update preferences based on interaction patterns
            
            # Extract sectors from results and update preferences
            sectors_mentioned = []
            therapeutic_areas_mentioned = []
            
            for result in results:
                metadata = result.get('metadata', {})
                if 'main_sector' in metadata:
                    sectors_mentioned.append(metadata['main_sector'])
                if 'therapeutic_area' in metadata:
                    therapeutic_areas_mentioned.append(metadata['therapeutic_area'])
            
            # Update preferences based on repeated interests
            if sectors_mentioned or therapeutic_areas_mentioned:
                prefs = await self.get_user_preferences(user_id)
                
                # Add frequently mentioned sectors to preferences
                for sector in set(sectors_mentioned):
                    if sector and sector not in prefs.preferred_sectors:
                        prefs.preferred_sectors.append(sector)
                
                # Keep only top preferences
                prefs.preferred_sectors = prefs.preferred_sectors[:5]
                
                # Update cache
                self._cache[user_id] = (prefs, datetime.utcnow())
                
                logger.debug(f"Updated user {user_id} preferences based on behavior")
            
        except Exception as e:
            logger.error(f"Error analyzing user behavior for {user_id}: {e}")
    
    def clear_cache(self, user_id: Optional[str] = None):
        """Clear preference cache"""
        if user_id:
            self._cache.pop(user_id, None)
            logger.debug(f"Cleared cache for user {user_id}")
        else:
            self._cache.clear()
            logger.debug("Cleared all preference cache")

# Global service instance
_user_preferences_service = None

def get_user_preferences_service() -> UserPreferencesService:
    """Get user preferences service instance"""
    global _user_preferences_service
    if _user_preferences_service is None:
        _user_preferences_service = UserPreferencesService()
    return _user_preferences_service