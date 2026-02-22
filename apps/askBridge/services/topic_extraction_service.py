#!/usr/bin/env python3
"""
Topic Extraction Service
Production-ready LLM-based topic extraction for conversation context
"""

import logging
from typing import Optional, Dict, Any, List
import json
import asyncio
from datetime import datetime
from config.agent_config import get_agent_config

logger = logging.getLogger(__name__)

class TopicExtractionService:
    """Production-ready topic extraction using LLM"""
    
    def __init__(self):
        self.config = get_agent_config()
        self._cache = {}  # Simple cache for repeated queries
    
    async def extract_topic_from_text(self, text: str) -> Optional[str]:
        """Extract main topic from conversation text using LLM"""
        try:
            # Check cache first
            text_key = hash(text[:200])  # Use first 200 chars as key
            if text_key in self._cache:
                cached_topic, cache_time = self._cache[text_key]
                # Cache for 1 hour
                if (datetime.utcnow() - cache_time).seconds < 3600:
                    return cached_topic
            
            # Fallback to keyword-based extraction if no OpenAI key
            if not self._has_openai_key():
                logger.warning("No OpenAI API key found, falling back to keyword-based extraction")
                topic = await self._extract_topic_keywords(text)
            else:
                # Use LLM-based extraction
                topic = await self._extract_topic_llm(text)
            
            # Cache the result
            self._cache[text_key] = (topic, datetime.utcnow())
            
            return topic
            
        except Exception as e:
            logger.error(f"Error extracting topic: {e}")
            # Fallback to keyword-based extraction
            return await self._extract_topic_keywords(text)
    
    async def _extract_topic_llm(self, text: str) -> Optional[str]:
        """Extract topic using OpenAI LLM"""
        try:
            from openai import AsyncOpenAI
            
            client = AsyncOpenAI()
            
            system_prompt = """Extract the main scientific/technology topic from this conversation text. 
            
            Return ONLY the topic name in 2-4 words. Focus on:
            - Medical/therapeutic areas (e.g., "Cancer Research", "Immunotherapy") 
            - Technology domains (e.g., "AI Drug Discovery", "Gene Therapy")
            - Device categories (e.g., "Medical Devices", "Diagnostic Tools")
            
            If no clear scientific topic is found, return "General Science".
            
            Examples:
            - Text about cancer treatments → "Cancer Research"
            - Text about AI in drug discovery → "AI Drug Discovery" 
            - Text about heart devices → "Cardiovascular Devices"
            - Text about general patents → "General Science"
            """
            
            # Truncate text to avoid token limits
            truncated_text = text[:1000] if len(text) > 1000 else text
            
            response = await client.chat.completions.create(
                model=self.config.openai_model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": f"Extract topic from: {truncated_text}"}
                ],
                max_tokens=self.config.topic_extraction_max_tokens,
                temperature=0.1,
                timeout=10.0  # 10 second timeout
            )
            
            topic = response.choices[0].message.content.strip()
            
            # Validate topic
            if len(topic) > 50 or len(topic) < 3:
                logger.warning(f"Invalid topic length: {topic}")
                return await self._extract_topic_keywords(text)
            
            # Filter out generic responses
            generic_responses = ["i cannot", "i don't know", "unclear", "no topic", "general"]
            if any(generic in topic.lower() for generic in generic_responses):
                return await self._extract_topic_keywords(text)
            
            logger.debug(f"Extracted topic via LLM: {topic}")
            return topic
            
        except Exception as e:
            logger.error(f"LLM topic extraction failed: {e}")
            return await self._extract_topic_keywords(text)
    
    async def _extract_topic_keywords(self, text: str) -> Optional[str]:
        """Fallback keyword-based topic extraction"""
        try:
            text_lower = text.lower()
            
            # Check for direct matches in configured keywords
            for keyword, topic in self.config.topic_keywords.items():
                if keyword.lower() in text_lower:
                    logger.debug(f"Extracted topic via keywords: {topic}")
                    return topic
            
            # Multi-word phrase detection
            phrases = [
                ("machine learning", "Machine Learning"),
                ("artificial intelligence", "Artificial Intelligence"),
                ("drug discovery", "Drug Discovery"),
                ("gene therapy", "Gene Therapy"),
                ("medical device", "Medical Devices"),
                ("cancer treatment", "Cancer Research"),
                ("immune therapy", "Immunotherapy")
            ]
            
            for phrase, topic in phrases:
                if phrase in text_lower:
                    logger.debug(f"Extracted topic via phrase: {topic}")
                    return topic
            
            # Patent-specific detection
            if "patent" in text_lower:
                # Try to detect patent domain
                domains = {
                    "drug": "Drug Development",
                    "device": "Medical Devices", 
                    "software": "Software Technology",
                    "hardware": "Hardware Technology",
                    "therapeutic": "Therapeutics",
                    "diagnostic": "Diagnostics"
                }
                
                for domain_key, domain_topic in domains.items():
                    if domain_key in text_lower:
                        logger.debug(f"Extracted patent domain topic: {domain_topic}")
                        return domain_topic
                
                return "Patent Technology"
            
            logger.debug("No specific topic found, returning None")
            return None
            
        except Exception as e:
            logger.error(f"Keyword-based topic extraction failed: {e}")
            return None
    
    async def extract_entities_from_text(self, text: str) -> Dict[str, List[str]]:
        """Extract key entities (patents, companies, technologies) from text"""
        try:
            if not self._has_openai_key():
                return await self._extract_entities_keywords(text)
            
            from openai import AsyncOpenAI
            client = AsyncOpenAI()
            
            system_prompt = """Extract key entities from this scientific/patent text. Return a JSON object with:
            {
                "patents": ["Patent Name 1", "Patent Name 2"],
                "technologies": ["Technology 1", "Technology 2"], 
                "companies": ["Company 1", "Company 2"],
                "therapeutic_areas": ["Area 1", "Area 2"]
            }
            
            Only include entities that are clearly mentioned. Return empty arrays if none found."""
            
            response = await client.chat.completions.create(
                model=self.config.openai_model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": f"Extract entities from: {text[:800]}"}
                ],
                max_tokens=200,
                temperature=0.1,
                timeout=10.0
            )
            
            try:
                entities = json.loads(response.choices[0].message.content)
                logger.debug(f"Extracted entities via LLM: {entities}")
                return entities
            except json.JSONDecodeError:
                return await self._extract_entities_keywords(text)
                
        except Exception as e:
            logger.error(f"LLM entity extraction failed: {e}")
            return await self._extract_entities_keywords(text)
    
    async def _extract_entities_keywords(self, text: str) -> Dict[str, List[str]]:
        """Fallback keyword-based entity extraction"""
        try:
            text_lower = text.lower()
            
            # Simple keyword-based extraction
            therapeutic_areas = []
            technologies = []
            
            # Therapeutic areas
            therapeutic_keywords = {
                "cancer": "Oncology",
                "heart": "Cardiovascular", 
                "immune": "Immunology",
                "brain": "Neurology",
                "drug": "Therapeutics"
            }
            
            for keyword, area in therapeutic_keywords.items():
                if keyword in text_lower:
                    therapeutic_areas.append(area)
            
            # Technologies  
            tech_keywords = ["ai", "machine learning", "gene therapy", "nanotechnology"]
            for keyword in tech_keywords:
                if keyword in text_lower:
                    technologies.append(keyword.title())
            
            return {
                "patents": [],  # Hard to extract without NER
                "technologies": list(set(technologies)),
                "companies": [],  # Hard to extract without NER
                "therapeutic_areas": list(set(therapeutic_areas))
            }
            
        except Exception as e:
            logger.error(f"Keyword entity extraction failed: {e}")
            return {"patents": [], "technologies": [], "companies": [], "therapeutic_areas": []}
    
    def _has_openai_key(self) -> bool:
        """Check if OpenAI API key is available"""
        import os
        return bool(os.getenv('OPENAI_API_KEY'))
    
    def clear_cache(self):
        """Clear topic extraction cache"""
        self._cache.clear()
        logger.debug("Cleared topic extraction cache")

# Global service instance
_topic_extraction_service = None

def get_topic_extraction_service() -> TopicExtractionService:
    """Get topic extraction service instance"""
    global _topic_extraction_service
    if _topic_extraction_service is None:
        _topic_extraction_service = TopicExtractionService()
    return _topic_extraction_service