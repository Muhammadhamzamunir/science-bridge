#!/usr/bin/env python3
"""
Intelligent Decision Agent for ScienceBridge
Uses LLM-based analysis with knowledge base guidance for intelligent routing
"""

import os
import logging
from enum import Enum
from typing import Dict, List, Optional, Any
from pydantic import BaseModel, Field
from datetime import datetime, timedelta
import re

logger = logging.getLogger(__name__)

def _parse_date_to_iso(date_str: str) -> Optional[str]:
    """Parse a wide variety of human-readable dates to ISO YYYY-MM-DD."""
    if not date_str:
        logger.debug(f"🔍 [DATE DETECTION] No date pattern matched for query: '{query}'")
        return None
    s = date_str.strip()
    
    # Remove common prefixes/suffixes that might interfere
    s = re.sub(r'^(post\s+date|date|posted|on|from|since):?\s*', '', s, flags=re.IGNORECASE)
    s = s.strip()
    
    # Direct ISO yyyy-mm-dd
    m = re.search(r'\b(\d{4})-(\d{1,2})-(\d{1,2})\b', s)
    if m:
        y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
        try:
            result = datetime(y, mo, d).strftime('%Y-%m-%d')
            logger.debug(f"✅ [DATE PARSE] ISO format: '{date_str}' -> {result}")
            return result
        except ValueError:
            logger.debug(f"🔍 [DATE DETECTION] No date pattern matched for query: '{query}'")
            return None
    
    # MM/DD/YYYY or MM.DD.YYYY or MM-DD-YYYY (US format)
    m = re.search(r'\b(\d{1,2})[\/\.\-](\d{1,2})[\/\.\-](\d{4})\b', s)
    if m:
        mo, d, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
        # Validate month and day ranges
        if 1 <= mo <= 12 and 1 <= d <= 31:
            try:
                result = datetime(y, mo, d).strftime('%Y-%m-%d')
                logger.debug(f"✅ [DATE PARSE] Slash format: '{date_str}' -> {result}")
                return result
            except ValueError:
                pass
    
    # Month DD, YYYY (supports short/long names) - e.g., "October 31, 2025"
    month_map = {
        'january': 1, 'jan': 1,
        'february': 2, 'feb': 2,
        'march': 3, 'mar': 3,
        'april': 4, 'apr': 4,
        'may': 5,
        'june': 6, 'jun': 6,
        'july': 7, 'jul': 7,
        'august': 8, 'aug': 8,
        'september': 9, 'sept': 9, 'sep': 9,
        'october': 10, 'oct': 10,
        'november': 11, 'nov': 11,
        'december': 12, 'dec': 12
    }
    
    # Try "Month DD, YYYY" format (most common in patent responses)
    # More flexible: handle with/without period, with/without comma
    patterns = [
        r'\b([A-Za-z]{3,12})\.?\s+(\d{1,2}),\s*(\d{4})\b',  # "October 31, 2025" or "Oct. 31, 2025"
        r'\b([A-Za-z]{3,12})\s+(\d{1,2}),\s*(\d{4})\b',     # "October 31, 2025" (no period)
    ]
    
    for pattern in patterns:
        m = re.search(pattern, s, re.IGNORECASE)
        if m:
            month_name = m.group(1).lower()
            d = int(m.group(2))
            y = int(m.group(3))
            mo = month_map.get(month_name)
            if mo:
                try:
                    result = datetime(y, mo, d).strftime('%Y-%m-%d')
                    logger.debug(f"✅ [DATE PARSE] Month format: '{date_str}' -> {result} (matched '{month_name}')")
                    return result
                except ValueError:
                    pass
    
    # DD Month YYYY (European format)
    m = re.search(r'\b(\d{1,2})\s+([A-Za-z]{3,12})\.?\s+(\d{4})\b', s, re.IGNORECASE)
    if m:
        d = int(m.group(1))
        month_name = m.group(2).lower()
        y = int(m.group(3))
        mo = month_map.get(month_name)
        if mo:
            try:
                result = datetime(y, mo, d).strftime('%Y-%m-%d')
                logger.debug(f"✅ [DATE PARSE] DD Month format: '{date_str}' -> {result}")
                return result
            except ValueError:
                pass
    
    logger.debug(f"⚠️ [DATE PARSE] Could not parse date: '{date_str}'")
    logger.debug(f"🔍 [DATE DETECTION] No date pattern matched for query: '{query}'")
    return None

def _extract_date_from_history(conversation_history: Optional[List[Dict[str, Any]]]) -> Optional[str]:
    """
    Look back through recent assistant messages to find a 'Post Date' or any parseable date.
    Returns ISO YYYY-MM-DD if found.
    """
    if not conversation_history:
        logger.debug("🔍 [DATE EXTRACTION] No conversation history provided")
        return None
    
    logger.debug(f"🔍 [DATE EXTRACTION] Scanning {len(conversation_history)} messages for dates")
    
    # Scan from most recent backwards
    for msg_idx, msg in enumerate(reversed(conversation_history[-10:])):
        content = msg.get('content', '') or ''
        role = msg.get('role', 'unknown')
        
        # Only check assistant messages (they contain patent information)
        if role != 'assistant':
            continue
            
        logger.debug(f"🔍 [DATE EXTRACTION] Checking message {msg_idx} (role: {role}, length: {len(content)})")
        
        # Prefer explicit Post Date label lines first (case-insensitive)
        for line in content.splitlines():
            line_lower = line.lower()
            if 'post date' in line_lower or 'post_date' in line_lower or 'posted' in line_lower:
                # Extract substring after colon, semicolon, or dash
                date_part = None
                for separator in [':', ';', '-', '—']:
                    if separator in line:
                        date_part = line.split(separator, 1)[1].strip()
                        break
                
                if not date_part:
                    date_part = line.strip()
                
                logger.debug(f"🔍 [DATE EXTRACTION] Found date line: '{line}' -> extracted: '{date_part}'")
                iso = _parse_date_to_iso(date_part)
                if iso:
                    logger.info(f"✅ [DATE EXTRACTION] Successfully extracted date: {iso} from '{date_part}'")
                    return iso
                else:
                    logger.debug(f"⚠️ [DATE EXTRACTION] Could not parse date from: '{date_part}'")
        
        # If not found in labeled lines, try scanning whole content for any date-like string
        # Try ISO format first (most reliable)
        m = re.search(r'\b(\d{4}-\d{1,2}-\d{1,2})\b', content)
        if m:
            iso = _parse_date_to_iso(m.group(1))
            if iso:
                logger.info(f"✅ [DATE EXTRACTION] Found ISO date in content: {iso}")
                return iso
        
        # Try Month DD, YYYY format (e.g., "October 31, 2025")
        # More flexible regex to handle various formats
        patterns = [
            r'\b([A-Za-z]{3,12})\.?\s+(\d{1,2}),\s*(\d{4})\b',  # "October 31, 2025" or "Oct. 31, 2025"
            r'\b([A-Za-z]{3,12})\s+(\d{1,2}),\s*(\d{4})\b',     # "October 31, 2025" (no period)
            r'\b(\d{1,2})\s+([A-Za-z]{3,12})\.?\s+(\d{4})\b',   # "31 October 2025"
        ]
        
        for pattern in patterns:
            m = re.search(pattern, content)
            if m:
                date_str = m.group(0)
                logger.debug(f"🔍 [DATE EXTRACTION] Found date pattern '{pattern}': '{date_str}'")
                iso = _parse_date_to_iso(date_str)
                if iso:
                    logger.info(f"✅ [DATE EXTRACTION] Successfully parsed: {iso} from '{date_str}'")
                    return iso
        
        # Try MM/DD/YYYY or DD/MM/YYYY
        m = re.search(r'\b(\d{1,2})[\/\.\-](\d{1,2})[\/\.\-](\d{4})\b', content)
        if m:
            date_str = m.group(0)
            logger.debug(f"🔍 [DATE EXTRACTION] Found slash date: '{date_str}'")
            iso = _parse_date_to_iso(date_str)
            if iso:
                logger.info(f"✅ [DATE EXTRACTION] Successfully parsed: {iso} from '{date_str}'")
                return iso
    
    logger.warning("⚠️ [DATE EXTRACTION] No date found in conversation history")
    return None

class QueryType(Enum):
    """Types of queries the system can handle"""
    GREETING = "greeting"
    RAG_SEARCH = "rag_search" 
    WEB_SEARCH = "web_search"
    COMBINED = "combined"
    GENERAL_QUESTION = "general_question"
    FILTERED_CONTENT = "filtered_content"

class DecisionResult(BaseModel):
    """Result of routing decision analysis"""
    query_type: QueryType
    confidence: float = Field(ge=0.0, le=1.0)
    reasoning: str
    requires_time_context: bool = Field(default=False)
    suggested_filters: List[str] = Field(default_factory=list)
    enhanced_query: Optional[str] = Field(default=None, description="Enhanced query with context for RAG searches")
    date_filter: Optional[Dict[str, str]] = Field(default=None, description="Date range filter for time-specific queries")
    region_filter: Optional[Any] = Field(default=None, description="Country/region filter - can be string or list of strings")
    result_limit: Optional[int] = Field(default=None, description="Maximum number of results to return")

class DecisionDeps(BaseModel):
    """Dependencies for decision making"""
    openai_api_key: str = Field(default_factory=lambda: os.getenv("OPENAI_API_KEY", ""))
    
    class Config:
        arbitrary_types_allowed = True

def detect_time_specific_query(query: str) -> Optional[Dict[str, Any]]:
    """
    Detect time-specific queries and calculate date ranges
    
    Returns:
        Dict with 'start_date' and 'end_date' in YYYY-MM-DD format, and optional 'limit',
        or None if not time-specific
    """
    query_lower = query.lower()
    logger.info(f"🔍 [DATE DETECTION] Checking query: '{query}' (lowercased: '{query_lower}')")
    today = datetime.now()
    
    # Check for "latest N" patterns first (e.g., "latest 5 patents")
    latest_n_match = re.search(r'\b(latest|recent|newest|most recent)\s+(\d+)\b', query_lower)
    if latest_n_match:
        limit = int(latest_n_match.group(2))
        return {
            'start_date': (today - timedelta(days=180)).strftime('%Y-%m-%d'),  # Last 6 months
            'end_date': today.strftime('%Y-%m-%d'),
            'limit': limit
        }
    
    # Time patterns and their calculations
    time_patterns = {
        # Latest/recent without a number (default to 1 for "the latest")
        r'\b(latest|most recent|newest)\b': lambda: {
            'start_date': (today - timedelta(days=180)).strftime('%Y-%m-%d'),  # Last 6 months
            'end_date': today.strftime('%Y-%m-%d'),
            'limit': 1
        },
        
        # Last week
        r'\b(last\s+week|past\s+week|week\s+ago)\b': lambda: {
            'start_date': (today - timedelta(days=today.weekday() + 7)).strftime('%Y-%m-%d'),
            'end_date': (today - timedelta(days=today.weekday() + 1)).strftime('%Y-%m-%d')
        },
        
        # This week
        r'\b(this\s+week|current\s+week)\b': lambda: {
            'start_date': (today - timedelta(days=today.weekday())).strftime('%Y-%m-%d'),
            'end_date': today.strftime('%Y-%m-%d')
        },
        
        # Last month
        r'\b(last\s+month|past\s+month|month\s+ago)\b': lambda: {
            'start_date': (today.replace(day=1) - timedelta(days=1)).replace(day=1).strftime('%Y-%m-%d'),
            'end_date': (today.replace(day=1) - timedelta(days=1)).strftime('%Y-%m-%d')
        },
        
        # This month
        r'\b(this\s+month|current\s+month)\b': lambda: {
            'start_date': today.replace(day=1).strftime('%Y-%m-%d'),
            'end_date': today.strftime('%Y-%m-%d')
        },
        
        # Last 7 days
        r'\b(last\s+7\s+days|past\s+7\s+days|7\s+days\s+ago)\b': lambda: {
            'start_date': (today - timedelta(days=7)).strftime('%Y-%m-%d'),
            'end_date': today.strftime('%Y-%m-%d')
        },
        
        # Last 30 days
        r'\b(last\s+30\s+days|past\s+30\s+days|30\s+days\s+ago)\b': lambda: {
            'start_date': (today - timedelta(days=30)).strftime('%Y-%m-%d'),
            'end_date': today.strftime('%Y-%m-%d')
        },
        
        # Last 3 months
        r'\b(last\s+3\s+months|past\s+3\s+months|3\s+months\s+ago)\b': lambda: {
            'start_date': (today - timedelta(days=90)).strftime('%Y-%m-%d'),
            'end_date': today.strftime('%Y-%m-%d')
        },
        
        # Last 6 months
        r'\b(last\s+6\s+months|past\s+6\s+months|6\s+months\s+ago)\b': lambda: {
            'start_date': (today - timedelta(days=180)).strftime('%Y-%m-%d'),
            'end_date': today.strftime('%Y-%m-%d')
        },
        
        # Last year
        r'\b(last\s+year|past\s+year|year\s+ago)\b': lambda: {
            'start_date': (today.replace(month=1, day=1) - timedelta(days=365)).strftime('%Y-%m-%d'),
            'end_date': (today.replace(month=1, day=1) - timedelta(days=1)).strftime('%Y-%m-%d')
        },
        
        # This year
        r'\b(this\s+year|current\s+year)\b': lambda: {
            'start_date': today.replace(month=1, day=1).strftime('%Y-%m-%d'),
            'end_date': today.strftime('%Y-%m-%d')
        },
        
        # Recent (last 2 weeks)
        r'\b(recent|recently)\b': lambda: {
            'start_date': (today - timedelta(days=14)).strftime('%Y-%m-%d'),
            'end_date': today.strftime('%Y-%m-%d')
        }
    }
    
    # Check for time patterns
    for pattern, date_calculator in time_patterns.items():
        if re.search(pattern, query_lower):
            return date_calculator()
    
    # Check for month names
    month_names = {
        'january': 1, 'jan': 1,
        'february': 2, 'feb': 2,
        'march': 3, 'mar': 3,
        'april': 4, 'apr': 4,
        'may': 5,
        'june': 6, 'jun': 6,
        'july': 7, 'jul': 7,
        'august': 8, 'aug': 8,
        'september': 9, 'sept': 9, 'sep': 9,
        'october': 10, 'oct': 10,
        'november': 11, 'nov': 11,
        'december': 12, 'dec': 12
    }
    
    # First, check for specific dates like "august 5", "august 5, 2025", "5 august", "Aug. 5, 2025", etc.
    for month_name, month_num in month_names.items():
        # Pattern 1: "august 5" or "august 5th" or "august 5, 2025" or "Aug. 5, 2025"
        # Handle both with and without period for abbreviations
        month_pattern = rf'{month_name}\.?'  # Match month name with optional period
        pattern1 = rf'\b{month_pattern}\s+(\d{{1,2}})(?:st|nd|rd|th)?(?:\s*,\s*(\d{{4}}))?\b'
        match1 = re.search(pattern1, query_lower)
        if match1:
            day = int(match1.group(1))
            year_str = match1.group(2)
            if year_str:
                year = int(year_str)
            else:
                # Default to current year, or last year if the date is in the future
                year = today.year
                if month_num > today.month or (month_num == today.month and day > today.day):
                    year = today.year - 1
            
            # Validate day is within month range
            from calendar import monthrange
            _, last_day = monthrange(year, month_num)
            if 1 <= day <= last_day:
                date_str = f"{year}-{month_num:02d}-{day:02d}"
                logger.info(f"📅 [DECISION] Detected specific date: {date_str} from query '{query}'")
                return {
                    'start_date': date_str,
                    'end_date': date_str
                }
        
        # Pattern 2: "5 august" or "5th august" or "5 august 2025"
        month_pattern = rf'{month_name}\.?'  # Match month name with optional period
        pattern2 = rf'\b(\d{{1,2}})(?:st|nd|rd|th)?\s+{month_pattern}(?:\s+(\d{{4}}))?\b'
        match2 = re.search(pattern2, query_lower)
        if match2:
            day = int(match2.group(1))
            year_str = match2.group(2)
            if year_str:
                year = int(year_str)
            else:
                # Default to current year, or last year if the date is in the future
                year = today.year
                if month_num > today.month or (month_num == today.month and day > today.day):
                    year = today.year - 1
            
            # Validate day is within month range
            from calendar import monthrange
            _, last_day = monthrange(year, month_num)
            if 1 <= day <= last_day:
                date_str = f"{year}-{month_num:02d}-{day:02d}"
                logger.info(f"📅 [DECISION] Detected specific date: {date_str} from query '{query}'")
                return {
                    'start_date': date_str,
                    'end_date': date_str
                }
        
        # Pattern 3: "from august 5" or "on august 5" - specific date with preposition
        month_pattern = rf'{month_name}\.?'  # Match month name with optional period
        pattern3 = rf'\b(from|on|since|after|before)\s+{month_pattern}\s+(\d{{1,2}})(?:st|nd|rd|th)?(?:\s*,\s*(\d{{4}}))?\b'
        match3 = re.search(pattern3, query_lower)
        if match3:
            day = int(match3.group(2))
            year_str = match3.group(3)
            if year_str:
                year = int(year_str)
            else:
                # Default to current year, or last year if the date is in the future
                year = today.year
                if month_num > today.month or (month_num == today.month and day > today.day):
                    year = today.year - 1
            
            # Validate day is within month range
            from calendar import monthrange
            _, last_day = monthrange(year, month_num)
            if 1 <= day <= last_day:
                date_str = f"{year}-{month_num:02d}-{day:02d}"
                logger.info(f"📅 [DECISION] Detected specific date with preposition: {date_str} from query '{query}'")
                return {
                    'start_date': date_str,
                    'end_date': date_str
                }
        
        # Pattern 4: "published on 9th october 2025" or "posted on october 9, 2025"
        month_pattern = rf'{month_name}\.?'  # Match month name with optional period
        pattern4 = rf'\b(published\s+on|posted\s+on|dated|date)\s+(\d{{1,2}})(?:st|nd|rd|th)?\s+{month_pattern}(?:\s+(\d{{4}}))?\b'
        match4 = re.search(pattern4, query_lower)
        if match4:
            day = int(match4.group(2))
            year_str = match4.group(3)
            if year_str:
                year = int(year_str)
            else:
                # Default to current year, or last year if the date is in the future
                year = today.year
                if month_num > today.month or (month_num == today.month and day > today.day):
                    year = today.year - 1
            
            # Validate day is within month range
            from calendar import monthrange
            _, last_day = monthrange(year, month_num)
            if 1 <= day <= last_day:
                date_str = f"{year}-{month_num:02d}-{day:02d}"
                logger.info(f"📅 [DECISION] Detected published/posted date: {date_str} from query '{query}'")
                return {
                    'start_date': date_str,
                    'end_date': date_str
                }
        
        # Pattern 5: "published on october 9, 2025" or "published on Aug. 5, 2025" (month before day)
        month_pattern = rf'{month_name}\.?'  # Match month name with optional period
        # More flexible pattern - allow question marks, periods, etc. at the end
        pattern5 = rf'\b(published\s+on|posted\s+on|dated|date)\s+{month_pattern}\s+(\d{{1,2}})(?:st|nd|rd|th)?(?:\s*,\s*(\d{{4}}))?'
        match5 = re.search(pattern5, query_lower)
        if match5:
            logger.info(f"🔍 [DATE DETECTION] Pattern 5 matched for month '{month_name}': {match5.groups()}")
            day = int(match5.group(2))
            year_str = match5.group(3)
            if year_str:
                year = int(year_str)
            else:
                # Default to current year, or last year if the date is in the future
                year = today.year
                if month_num > today.month or (month_num == today.month and day > today.day):
                    year = today.year - 1
            
            # Validate day is within month range
            from calendar import monthrange
            _, last_day = monthrange(year, month_num)
            if 1 <= day <= last_day:
                date_str = f"{year}-{month_num:02d}-{day:02d}"
                logger.info(f"📅 [DECISION] Detected published/posted date (month first): {date_str} from query '{query}'")
                return {
                    'start_date': date_str,
                    'end_date': date_str
                }
    
    # Check for month ranges (without specific day)
    for month_name, month_num in month_names.items():
        if re.search(rf'\b(from|in|during|for)\s+{month_name}\b', query_lower):
            # Determine the year - if month is in the future relative to today, use last year
            year = today.year
            if month_num > today.month:
                year = today.year - 1
            
            # Calculate start and end dates for the month
            from calendar import monthrange
            _, last_day = monthrange(year, month_num)
            
            return {
                'start_date': f"{year}-{month_num:02d}-01",
                'end_date': f"{year}-{month_num:02d}-{last_day:02d}"
            }
    
    logger.info(f"❌ [DATE DETECTION] No date pattern matched for query: '{query}'")
    return None

async def make_routing_decision(query: str, conversation_context=None, conversation_history=None) -> DecisionResult:
    """
    Intelligent routing decision using LLM with knowledge base guidance
    
    Args:
        query: User's query
        conversation_context: Optional conversation context for better decision making
        conversation_history: Optional conversation history (list of messages)
        
    Returns:
        DecisionResult with routing decision
    """
    try:
        # Use LLM-based decision making with knowledge base guidance
        # The LLM will now handle date detection as part of its analysis
        decision_result = await _llm_based_routing_decision(query, conversation_context, conversation_history)
        
        # Handle pronoun-based date references like "this date", "that date" from conversation history
        # Only if LLM didn't detect a date
        if not decision_result.date_filter:
            query_lower = query.lower()
            if re.search(r'\b(from|on)\s+(this|that)\s+(date|day)\b', query_lower) or \
               re.search(r'\b(same\s+date|this\s+date|that\s+date)\b', query_lower):
                extracted_iso = _extract_date_from_history(conversation_history or [])
                if extracted_iso:
                    decision_result.date_filter = {
                        'start_date': extracted_iso,
                        'end_date': extracted_iso
                    }
                    decision_result.requires_time_context = True
                    logger.info(f"🕒 [DECISION] Resolved pronoun-based date to {extracted_iso}")
        
        return decision_result
        
    except Exception as e:
        logger.error(f"❌ [DECISION] Error in routing decision: {e}", exc_info=True)
        return DecisionResult(
            query_type=QueryType.GENERAL_QUESTION,
            confidence=0.5,
            reasoning=f"Error in decision analysis: {str(e)[:200]}"
        )

# [Rest of the file remains unchanged...]

async def _llm_based_routing_decision(query: str, conversation_context=None, conversation_history=None) -> DecisionResult:
    """
    Use LLM to make intelligent routing decisions with knowledge base guidance
    """
    # Get current date for prompt
    current_date = datetime.now()
    current_date_str = current_date.strftime("%B %d, %Y")
    current_date_iso = current_date.strftime("%Y-%m-%d")
    current_datetime_str = current_date.strftime("%Y-%m-%d %H:%M:%S")
    
    # Calculate 6 months ago for "latest" queries (approximately 180 days)
    six_months_ago = current_date - timedelta(days=180)
    six_months_ago_str = six_months_ago.strftime("%Y-%m-%d")
    
    # Build context information for LLM
    context_info = ""
    if conversation_history:
        # Use conversation history if available - get more messages for better context
        recent_messages = conversation_history[-5:]  # Last 5 messages for better context
        
        # Build context with full patent information
        context_parts = []
        for msg in recent_messages:
            role = msg.get('role', 'unknown')
            content = msg.get('content', '')
            
            # For assistant messages with patent information, keep more content
            if role == "assistant" and any(keyword in content.lower() for keyword in ['patent', 'ip id', 'university', 'sector']):
                # Keep more content for patent information
                if len(content) > 1500:
                    content = content[:1500] + "..."
            else:
                # Truncate other messages normally
                if len(content) > 300:
                    content = content[:300] + "..."
            
            context_parts.append(f"- {role}: {content}")
        
        context_info = f"""
Recent conversation context (last {len(recent_messages)} messages):
{chr(10).join(context_parts)}

IMPORTANT: Look at this conversation history to understand what the user is referring to. If they mention "the second one", "last one", "this", "it", etc., they are referring to specific items mentioned in the conversation above.
"""
        
        # Debug logging
        logger.debug(f"🔍 [DECISION] Conversation history length: {len(conversation_history)}")
        logger.debug(f"🔍 [DECISION] Recent messages: {len(recent_messages)}")
        logger.debug(f"🔍 [DECISION] Context info length: {len(context_info)}")
        logger.debug(f"🔍 [DECISION] Context preview: {context_info[:500]}...")
    elif conversation_context and conversation_context.recent_messages:
        # Fallback to conversation context
        recent_messages = conversation_context.recent_messages[-5:]  # Last 5 messages
        context_info = f"""
Recent conversation context:
{chr(10).join([f"- {msg.get('role', 'unknown')}: {msg.get('content', '')[:300]}..." for msg in recent_messages])}
"""
    
    # Create comprehensive knowledge base prompt
    knowledge_base_prompt = f"""
    You are an intelligent routing agent for ScienceBridge, a patent and research platform. Analyze the user query and determine the best routing strategy.

    Current Date and Time: {current_datetime_str}
    
    🚨 **CRITICAL INSTRUCTION FOR DATE CALCULATIONS** 🚨
    - You MUST use the "Current Date and Time" provided above as "TODAY" for all relative date calculations.
    - DO NOT use your training data cutoff date or any other date.
    - If the user asks for "recent" or "past year", calculate relative to {current_datetime_str}.
    - Example: If today is 2025-05-01 and user asks for "past year", the range is 2024-05-01 to 2025-05-01.

🚨 **FIRST: CHECK FOR DATES IN THE QUERY - THIS IS CRITICAL 🚨**

Before doing anything else, check if the query contains ANY date information:
- Look for: "Aug. 5, 2025", "August 5, 2025", "2025-08-05", "published on", "from", "on [date]", "dated"
- If you see ANY date, you MUST:
  1. Set requires_time_context: true (NOT false!)
  2. Extract the date and convert to ISO format (YYYY-MM-DD)
  3. Set date_filter: {{"start_date": "YYYY-MM-DD", "end_date": "YYYY-MM-DD"}}
  4. For single dates like "Aug. 5, 2025", use: {{"start_date": "2025-08-05", "end_date": "2025-08-05"}}

**DATE DETECTION EXAMPLES:**
- "any ip published on Aug. 5, 2025" → requires_time_context: true, date_filter: {{"start_date": "2025-08-05", "end_date": "2025-08-05"}}
- "IPs from last month" (today is Dec 1, 2025) → requires_time_context: true, date_filter: {{"start_date": "2025-11-01", "end_date": "2025-11-30"}}
- "show me patents" (no date) → requires_time_context: false, date_filter: null

**⚠️ CRITICAL RULE: If the query mentions a date, requires_time_context MUST be true and date_filter MUST be provided!**

**AVAILABLE ROUTING OPTIONS:**
1. **RAG_SEARCH** - Use our patent database (ChromaDB)
   - Best for: Retrieving internal data, patent specifics, technology details, university research.
   - Logic: User wants facts contained WITHIN the database (e.g., "who invented this?", "details of patent X").

2. **WEB_SEARCH** - Use current web information  
   - Best for: General external knowledge, recent developments, market trends, news.
   - Logic: User wants facts purely OUTSIDE the database (e.g., "what is the market size for AI?", "news about Pfizer").

3. **COMBINED** - Use both RAG and web search
   - Best for: Bridging internal context with external knowledge.
   - Logic: User asks for external information (trends, news, papers) ABOUT a specific internal asset (patent, technology) mentioned in the conversation.
   - **Trigger:** When the query requires RAG to *identify/understand* the subject ("this IP", "that patent") BUT requires Web to *answer* the question ("recent papers", "new applications", "competitors").

4. **GREETING** - ONLY initial greetings that start a conversation.
   - Examples: "hello", "hi", "good morning".

5. **FILTERED_CONTENT** - Inappropriate content.

6. **GENERAL_QUESTION** - General questions, conversational acknowledgments, and definitions.
   - Examples: "what is machine learning", "thank you", "explain the concept of X".

**CONTEXT AWARENESS RULES - BE INTELLIGENT:**
- **CRITICAL:** Distinguish between *finding* an IP (RAG), *learning* a concept (GENERAL), and *researching* an IP's ecosystem (COMBINED).
- **Patent-Specific References:** "second one", "this patent", "that IP" usually trigger RAG *unless* the user asks for external data about it.

**CURRENT QUERY:** {query}

{context_info}

**🤔 THINKING PROCESS - DATA SOURCE ANALYSIS:**

Before deciding, perform this 3-step check to determine where the answer lives:

1. **Step 1: Identify the Subject.**
   - Is the user talking about a specific Patent/IP from the context? (e.g., "this IP", "the second one", "that patent")
   - *If YES:* You need RAG context to identify exactly what "this IP" is.

2. **Step 2: Identify the Request.**
   - Is the user asking for static details? (inventors, claims, description) → **RAG_SEARCH**
   - Is the user asking for external/evolving info? (state of the art, recent papers, market competitors, news, future outlook, literature reviews, advancements etc or similar words like that) → **WEB_SEARCH intent**

3. **Step 3: Determine the Intersection (The COMBINED Logic).**
   - **Subject (Internal) + Request (Internal) = RAG_SEARCH**
     - Example: "Who invented *this patent*?" (Both in DB)
   - **Subject (External) + Request (External) = WEB_SEARCH**
     - Example: "What are the latest trends in *AI*?" (General topic, external info)
   - **Subject (Internal) + Request (External) = COMBINED**
     - Example: "What are the recent advancements for *this patent*?"
       - *Why:* You must first resolve "*this patent*" (RAG) to get the keywords, then search the web for "*advancements*" (WEB).
     - Example: "Find me papers related to *that technology*."
       - *Why:* You must resolve "*that technology*" (RAG) to know what to search for on the web.

**QUERY OPTIMIZATION FOR RAG & WEB:**

When creating the `enhanced_query`:
1. **For COMBINED/WEB queries referencing context:**
   - You MUST replace pronouns ("this IP", "it") with the **actual specific keywords/title** from the context.
   - A query like "recent advancements for this IP" is useless to a search engine.
 
2. **For General RAG:**
   - Expand vague terms and include technical synonyms but if its the title of an ip, do not expand it or change it.

**ANALYSIS INSTRUCTIONS:**
Respond with a JSON object containing:
{{
    "query_type": "RAG_SEARCH|WEB_SEARCH|COMBINED|GREETING|FILTERED_CONTENT|GENERAL_QUESTION",
    "confidence": 0.0-1.0,
    "reasoning": "Explain the decision based on the Data Source Analysis (Internal Subject vs External Request)",
    "requires_time_context": true/false,
    "enhanced_query": "Optimized query string. IF query refers to context ('this IP'), REPLACE pronouns with actual entity names. REQUIRED for RAG/WEB/COMBINED.",
    "date_filter": {{"start_date": "YYYY-MM-DD", "end_date": "YYYY-MM-DD"}} or null,
    "region_filter": "Country/Region name" or null
}}

**🚨 REMINDER:**
- If the user asks about "it", "this", or "that" → Check if they want **static details** (RAG) or **external context** (COMBINED).
- "Who wrote this?" → RAG (Static detail)
- "Has this been cited recently?" → COMBINED (External update about internal item)
- "Is this technology used in industry?" → COMBINED (External usage of internal item)
- "What can you tell me about the/this/that technology /Ip / patent (technology name) → DONT over enhance the query, keep the title from the original query
- "When there is combined search for a specific ip or a patent, keep the rag search query simple, and use the name of the patent for the enhanced query section. 
"""

    try:
        # Use OpenAI to analyze the query
        from openai import AsyncOpenAI
        import json
        
        client = AsyncOpenAI()
        response = await client.chat.completions.create(
            model="gpt-4o",
            messages=[
                {"role": "system", "content": knowledge_base_prompt},
                {"role": "user", "content": f"Analyze this query: {query}"}
            ],
            temperature=0.1,
            max_tokens=1500  # Increased to allow for detailed enhanced queries and comprehensive analysis
        )
        
        # Parse LLM response
        llm_response = response.choices[0].message.content.strip()
        print(f"🤖 [DECISION] LLM Analysis: {llm_response}")
        
        # Clean up response and parse JSON
        if llm_response.startswith("```json"):
            llm_response = llm_response[7:-3].strip()
        elif llm_response.startswith("```"):
            llm_response = llm_response[3:-3].strip()
        
        decision_data = json.loads(llm_response)
        
        # Map response to QueryType
        query_type_mapping = {
            "RAG_SEARCH": QueryType.RAG_SEARCH,
            "WEB_SEARCH": QueryType.WEB_SEARCH,
            "COMBINED": QueryType.COMBINED,
            "GREETING": QueryType.GREETING,
            "FILTERED_CONTENT": QueryType.FILTERED_CONTENT,
            "GENERAL_QUESTION": QueryType.GENERAL_QUESTION
        }
        
        query_type = query_type_mapping.get(
            decision_data.get("query_type", "GENERAL_QUESTION"),
            QueryType.GENERAL_QUESTION
        )
        
        confidence = float(decision_data.get("confidence", 0.5))
        reasoning = decision_data.get("reasoning", "LLM-based decision")
        requires_time_context = decision_data.get("requires_time_context", False)
        enhanced_query = decision_data.get("enhanced_query")
        date_filter = decision_data.get("date_filter")
        region_filter = decision_data.get("region_filter")
        
        # Debug: Print what we got from LLM
        print(f"🔍 [DECISION] LLM returned - requires_time_context: {requires_time_context}, date_filter: {date_filter}, region_filter: {region_filter}")
        logger.info(f"🔍 [DECISION] LLM returned - requires_time_context: {requires_time_context}, date_filter: {date_filter}, region_filter: {region_filter}")
        
        # ALWAYS check for dates in the query, regardless of what LLM said
        # This is a safety net because LLM sometimes misses dates
        # Check if date_filter is None, null, empty dict, or missing required keys
        if not date_filter or (isinstance(date_filter, dict) and not date_filter.get("start_date")):
            logger.info(f"🔍 [DECISION] Checking query for dates (LLM didn't provide date_filter): '{query}'")
            print(f"🔍 [DECISION] Checking query for dates (LLM didn't provide date_filter): '{query}'")
            # Try to extract date from query using simple patterns
            # datetime is already imported at the top of the file
            today = datetime.now()
            
            # Check for "latest", "recent", "newest", "most recent" queries
            latest_keywords = ['latest', 'recent', 'newest', 'most recent', 'new', 'newly', 'fresh', 'current', 'up-to-date', 'up to date', 'just published', 'just released', 'recently published', 'recently released']
            if any(keyword in query.lower() for keyword in latest_keywords):
                # Calculate 6 months ago (approximately 180 days)
                six_months_ago = today - timedelta(days=180)
                date_filter = {
                    "start_date": six_months_ago.strftime('%Y-%m-%d'),
                    "end_date": today.strftime('%Y-%m-%d')
                }
                requires_time_context = True
                logger.info(f"✅ [DECISION] Extracted 'latest/recent' query - using last 6 months: {date_filter['start_date']} to {date_filter['end_date']}")
                print(f"✅ [DECISION] Extracted 'latest/recent' query - using last 6 months: {date_filter['start_date']} to {date_filter['end_date']}")
            
            # Try ISO format first (only if we haven't already set date_filter)
            if not date_filter:
                iso_match = re.search(r'\b(\d{4})-(\d{1,2})-(\d{1,2})\b', query)
                if iso_match:
                    year, month, day = int(iso_match.group(1)), int(iso_match.group(2)), int(iso_match.group(3))
                    try:
                        date_str = f"{year}-{month:02d}-{day:02d}"
                        date_filter = {"start_date": date_str, "end_date": date_str}
                        requires_time_context = True
                        logger.info(f"✅ [DECISION] Extracted ISO date from query: {date_str}")
                    except:
                        pass
            
            # Try "Month Day, Year" format (e.g., "Aug. 5, 2025", "August 5, 2025")
            if not date_filter:
                month_names = {
                    'january': 1, 'jan': 1, 'february': 2, 'feb': 2, 'march': 3, 'mar': 3,
                    'april': 4, 'apr': 4, 'may': 5, 'june': 6, 'jun': 6, 'july': 7, 'jul': 7,
                    'august': 8, 'aug': 8, 'september': 9, 'sept': 9, 'sep': 9,
                    'october': 10, 'oct': 10, 'november': 11, 'nov': 11, 'december': 12, 'dec': 12
                }
                # Pattern: "Aug. 5, 2025" or "August 5, 2025" or "published on Aug. 5, 2025"
                pattern = r'\b([A-Za-z]+)\.?\s+(\d{1,2}),\s*(\d{4})\b'
                print(f"🔍 [DECISION] Trying pattern: {pattern} on query: '{query.lower()}'")
                match = re.search(pattern, query.lower())
                if match:
                    print(f"✅ [DECISION] Pattern matched! Groups: {match.groups()}")
                    month_name = match.group(1).lower()
                    day = int(match.group(2))
                    year = int(match.group(3))
                    month_num = month_names.get(month_name)
                    print(f"🔍 [DECISION] Extracted: month='{month_name}' ({month_num}), day={day}, year={year}")
                    if month_num:
                        try:
                            date_str = f"{year}-{month_num:02d}-{day:02d}"
                            date_filter = {"start_date": date_str, "end_date": date_str}
                            requires_time_context = True
                            logger.info(f"✅ [DECISION] Extracted date from query: {date_str} (from '{month_name} {day}, {year}')")
                            print(f"✅ [DECISION] Extracted date from query: {date_str} (from '{month_name} {day}, {year}')")
                        except Exception as e:
                            logger.warning(f"⚠️ [DECISION] Error parsing date: {e}")
        
        # If requires_time_context is true but no date_filter provided, try to extract from query
        if requires_time_context and not date_filter:
            logger.warning(f"⚠️ [DECISION] LLM set requires_time_context=true but didn't provide date_filter. Attempting fallback extraction from query: '{query}'")
            # Fallback: Try to extract date from query using simple patterns
            # datetime is already imported at the top of the file
            today = datetime.now()
            
            # Try ISO format first
            iso_match = re.search(r'\b(\d{4})-(\d{1,2})-(\d{1,2})\b', query)
            if iso_match:
                year, month, day = int(iso_match.group(1)), int(iso_match.group(2)), int(iso_match.group(3))
                try:
                    date_str = f"{year}-{month:02d}-{day:02d}"
                    date_filter = {"start_date": date_str, "end_date": date_str}
                    logger.info(f"✅ [DECISION] Fallback extracted ISO date: {date_str}")
                except:
                    pass
            
            # Try "Month Day, Year" format
            if not date_filter:
                month_names = {
                    'january': 1, 'jan': 1, 'february': 2, 'feb': 2, 'march': 3, 'mar': 3,
                    'april': 4, 'apr': 4, 'may': 5, 'june': 6, 'jun': 6, 'july': 7, 'jul': 7,
                    'august': 8, 'aug': 8, 'september': 9, 'sept': 9, 'sep': 9,
                    'october': 10, 'oct': 10, 'november': 11, 'nov': 11, 'december': 12, 'dec': 12
                }
                pattern = r'\b([A-Za-z]+)\.?\s+(\d{1,2}),\s*(\d{4})\b'
                match = re.search(pattern, query.lower())
                if match:
                    month_name = match.group(1).lower()
                    day = int(match.group(2))
                    year = int(match.group(3))
                    month_num = month_names.get(month_name)
                    if month_num:
                        try:
                            date_str = f"{year}-{month_num:02d}-{day:02d}"
                            date_filter = {"start_date": date_str, "end_date": date_str}
                            logger.info(f"✅ [DECISION] Fallback extracted date: {date_str}")
                        except:
                            pass
            
            if not date_filter:
                logger.error(f"❌ [DECISION] Could not extract date from query even with fallback: '{query}'")
                # Set requires_time_context to false if we can't extract the date
                requires_time_context = False
        
        # Validate and normalize date filter if provided
        if date_filter:
            # Ensure date filter has correct format
            if isinstance(date_filter, dict) and "start_date" in date_filter and "end_date" in date_filter:
                # Validate ISO date format
                try:
                    datetime.strptime(date_filter["start_date"], "%Y-%m-%d")
                    datetime.strptime(date_filter["end_date"], "%Y-%m-%d")
                    requires_time_context = True
                    logger.info(f"📅 [DECISION] LLM detected date filter: {date_filter['start_date']} to {date_filter['end_date']}")
                except (ValueError, KeyError) as e:
                    logger.warning(f"⚠️ [DECISION] Invalid date filter format from LLM: {date_filter}, error: {e}")
                    date_filter = None
            else:
                logger.warning(f"⚠️ [DECISION] Invalid date filter structure from LLM: {date_filter}")
                date_filter = None
        
        # For searches that need enhancement, ensure we have an enhanced query
        if query_type in [QueryType.RAG_SEARCH, QueryType.WEB_SEARCH, QueryType.COMBINED] and not enhanced_query:
            enhanced_query = query  # Fallback to original query if no enhancement provided
        
        # Final check: If requires_time_context is true but we still don't have a date_filter, 
        # this is a critical error - we MUST extract it
        if requires_time_context and not date_filter:
            logger.error(f"❌ [DECISION] CRITICAL: requires_time_context=true but date_filter is still None! Query: '{query}'")
            print(f"❌ [DECISION] CRITICAL: requires_time_context=true but date_filter is still None! Query: '{query}'")
            # Force extraction one more time as last resort
            # datetime and re are already imported at the top of the file
            month_names = {
                'january': 1, 'jan': 1, 'february': 2, 'feb': 2, 'march': 3, 'mar': 3,
                'april': 4, 'apr': 4, 'may': 5, 'june': 6, 'jun': 6, 'july': 7, 'jul': 7,
                'august': 8, 'aug': 8, 'september': 9, 'sept': 9, 'sep': 9,
                'october': 10, 'oct': 10, 'november': 11, 'nov': 11, 'december': 12, 'dec': 12
            }
            pattern = r'\b([A-Za-z]+)\.?\s+(\d{1,2}),\s*(\d{4})\b'
            match = re.search(pattern, query.lower())
            if match:
                month_name = match.group(1).lower()
                day = int(match.group(2))
                year = int(match.group(3))
                month_num = month_names.get(month_name)
                if month_num:
                    try:
                        date_str = f"{year}-{month_num:02d}-{day:02d}"
                        date_filter = {"start_date": date_str, "end_date": date_str}
                        logger.info(f"✅ [DECISION] LAST RESORT: Extracted date: {date_str}")
                        print(f"✅ [DECISION] LAST RESORT: Extracted date: {date_str}")
                    except Exception as e:
                        logger.error(f"❌ [DECISION] Failed to extract date even in last resort: {e}")
        
        print(f"✅ [DECISION] LLM Decision: {query_type.value} (confidence: {confidence:.2%}) - {reasoning}")
        if enhanced_query and enhanced_query != query:
            print(f"🔧 [DECISION] Enhanced query: '{enhanced_query}'")
        if date_filter:
            print(f"📅 [DECISION] Date filter: {date_filter['start_date']} to {date_filter['end_date']}")
        else:
            print(f"⚠️ [DECISION] No date filter set (requires_time_context: {requires_time_context})")
        if region_filter:
            print(f"[DECISION] Region filter: {region_filter}")
        
        return DecisionResult(
            query_type=query_type,
            confidence=confidence,
            reasoning=reasoning,
            requires_time_context=requires_time_context,
            enhanced_query=enhanced_query,
            date_filter=date_filter,
            region_filter=region_filter
        )
        
    except Exception as e:
        print(f"❌ [DECISION] LLM analysis failed: {e}")
        logger.error(f"❌ [DECISION] LLM analysis failed: {e}", exc_info=True)
        # Try to extract date from query even if LLM failed
        date_filter = None
        try:
            # Extract date from query as fallback
            month_names = {
                'january': 1, 'jan': 1, 'february': 2, 'feb': 2, 'march': 3, 'mar': 3,
                'april': 4, 'apr': 4, 'may': 5, 'june': 6, 'jun': 6, 'july': 7, 'jul': 7,
                'august': 8, 'aug': 8, 'september': 9, 'sept': 9, 'sep': 9,
                'october': 10, 'oct': 10, 'november': 11, 'nov': 11, 'december': 12, 'dec': 12
            }
            pattern = r'\b([A-Za-z]+)\.?\s+(\d{1,2}),\s*(\d{4})\b'
            match = re.search(pattern, query.lower())
            if match:
                month_name = match.group(1).lower()
                day = int(match.group(2))
                year = int(match.group(3))
                month_num = month_names.get(month_name)
                if month_num:
                    date_str = f"{year}-{month_num:02d}-{day:02d}"
                    date_filter = {"start_date": date_str, "end_date": date_str}
                    logger.info(f"✅ [DECISION] Extracted date from query during error recovery: {date_str}")
        except Exception as date_error:
            logger.warning(f"⚠️ [DECISION] Could not extract date during error recovery: {date_error}")
        
        # Fallback to simple heuristics but preserve date_filter if extracted
        result = _fallback_decision(query, conversation_context, conversation_history)
        if date_filter:
            result.date_filter = date_filter
            result.requires_time_context = True
            logger.info(f"✅ [DECISION] Added extracted date filter to fallback decision: {date_filter}")
        return result

def _simple_query_enhancement(query: str, conversation_history=None) -> str:
    """Simple query enhancement for fallback scenarios"""
    if not conversation_history:
        return query
    
    # Look for recent patent information in conversation
    recent_patent_info = None
    for msg in conversation_history[-5:]:  # Check last 5 messages
        if msg.get('role') == 'assistant' and msg.get('content'):
            content = msg['content']
            # Look for patent titles or specific technology names
            if any(keyword in content.lower() for keyword in ['patent', 'technology', 'university', 'ip id']):
                # Extract potential patent title or technology name
                lines = content.split('\n')
                for line in lines:
                    if '**' in line and any(keyword in line.lower() for keyword in ['patent', 'technology', 'cancer', 'treatment', 'prediction']):
                        # Extract text between ** markers
                        import re
                        match = re.search(r'\*\*(.*?)\*\*', line)
                        if match:
                            recent_patent_info = match.group(1).strip()
                            break
                if recent_patent_info:
                    break
    
    # Enhance query by replacing pronouns with specific terms
    enhanced_query = query
    if recent_patent_info and 'it' in query.lower():
        enhanced_query = query.replace(' it ', f' {recent_patent_info} ')
        enhanced_query = enhanced_query.replace(' it?', f' {recent_patent_info}?')
        enhanced_query = enhanced_query.replace(' it.', f' {recent_patent_info}.')
    
    return enhanced_query

def _fallback_decision(query: str, conversation_context=None, conversation_history=None) -> DecisionResult:
    """Simple fallback decision logic if LLM fails"""
    query_lower = query.lower().strip()
    
    # Check for specific query types first (more specific patterns)
    
    # Check for COMBINED intent (patent + market/news)
    patent_terms = ["patent", "research", "university", "technology", "innovation", " ip ", " ips ", "intellectual property", "ip technologies"]
    market_terms = ["market", "investment", "commercial", "trend", "news", "competitor", "analysis", "latest", "recent"]
    
    has_patent_term = any(term in query_lower for term in patent_terms)
    has_market_term = any(term in query_lower for term in market_terms)
    
    if has_patent_term and has_market_term:
        return DecisionResult(
            query_type=QueryType.COMBINED,
            confidence=0.85,
            reasoning="Combined patent and market/news intent detected in fallback",
            enhanced_query=query
        )
    
    # Check for market research, investment, pros/cons queries
    if any(term in query_lower for term in ["market research", "investment", "pros and cons", "invest", "market analysis"]):
        return DecisionResult(
            query_type=QueryType.WEB_SEARCH,
            confidence=0.8,
            reasoning="Market research/investment query detected in fallback",
            enhanced_query=_simple_query_enhancement(query, conversation_history)
        )
    
    # Check for time-sensitive queries
    if any(term in query_lower for term in ["recent", "current", "latest", "new", "today"]):
        return DecisionResult(
            query_type=QueryType.WEB_SEARCH,
            confidence=0.7,
            reasoning="Time-sensitive query detected in fallback",
            enhanced_query=_simple_query_enhancement(query, conversation_history)
        )
    
    # Check for ONLY initial greetings (not conversational acknowledgments)
    # Conversational acknowledgments like "thank you", "thanks", "okay" should be GENERAL_QUESTION
    initial_greetings = ["hello", "hi ", " hi", "hey ", " hey", "good morning", "good afternoon", "good evening"]
    conversational_acks = ["thank", "thanks", "okay", "ok ", " ok", "got it", "cool", "nice", "awesome", "great", "interesting", "i see"]
    
    # Check if it's a conversational acknowledgment first (should go to LLM)
    if any(ack in query_lower for ack in conversational_acks):
        return DecisionResult(
            query_type=QueryType.GENERAL_QUESTION,
            confidence=0.9,
            reasoning="Conversational acknowledgment detected - routing to LLM for natural response"
        )
    
    # Check for initial greetings (can use canned response)
    if any(greeting in query_lower for greeting in initial_greetings):
        return DecisionResult(
            query_type=QueryType.GREETING,
            confidence=0.9,
            reasoning="Initial greeting detected in fallback"
        )
    
    # Check for obvious patent/research terms
    if any(term in query_lower for term in ["patent", "research", "university", "technology", "innovation", " ip ", " ips ", "intellectual property", "ip technologies"]):
        return DecisionResult(
            query_type=QueryType.RAG_SEARCH,
            confidence=0.7,
            reasoning="Patent/research terms detected in fallback",
            enhanced_query=query
        )
    
    # Check for general knowledge questions (definitions, explanations) - even with patent context
    general_knowledge_patterns = [
        "what is", "what are", "how does", "how do", "explain", "define", 
        "tell me about the concept", "describe the mechanism", "how it works"
    ]
    if any(pattern in query_lower for pattern in general_knowledge_patterns):
        # Check if this is asking for a DEFINITION or EXPLANATION vs asking about a specific patent
        # "what is autoimmune disorder" = general knowledge
        # "what is the second patent" = contextual reference to patent
        is_definition_question = any(word in query_lower for word in ["disorder", "disease", "therapy", "treatment", "mechanism", "process", "concept", "method", "technique"])
        is_patent_reference = any(word in query_lower for word in ["patent", "one", "first", "second", "third", "technology from", "ip", "research from"])
        
        if is_definition_question and not is_patent_reference:
            return DecisionResult(
                query_type=QueryType.GENERAL_QUESTION,
                confidence=0.9,
                reasoning="General knowledge/definition question detected - not a patent query"
            )
    
    # Check for contextual references to specific patents (numbered items, specific IPs)
    patent_specific_terms = ["the first one", "the second one", "second patent", "first patent", "last one", "last patent", "whose", "who invented", "details of that patent", "tell me about that patent", "give me details about this technology"]
    if any(term in query_lower for term in patent_specific_terms):
        # Check if conversation history has patent information
        has_patent_context = False
        if conversation_history:
            for msg in conversation_history[-10:]:  # Check last 10 messages for better context
                if msg.get('role') == 'assistant' and msg.get('content'):
                    content = msg['content'].lower()
                    if any(keyword in content for keyword in ['patent', 'ip id', 'university', 'technology', 'sector', 'therapeutic area']):
                        has_patent_context = True
                        break
        
        if has_patent_context:
            return DecisionResult(
                query_type=QueryType.RAG_SEARCH,
                confidence=0.9,
                reasoning="Patent-specific contextual reference detected with patent context in fallback",
                enhanced_query=_simple_query_enhancement(query, conversation_history)
            )
    
    # Default to general question
    return DecisionResult(
        query_type=QueryType.GENERAL_QUESTION,
        confidence=0.5,
        reasoning="Default fallback decision"
    )

def get_greeting_response(user_context: Optional[Dict[str, Any]] = None) -> str:
    """Generate appropriate greeting responses with personalization"""
    import random
    
    # Base greetings
    base_greetings = [
        "Hello! I'm here to help you explore life sciences and medical device technologies. What can I assist you with today?",
        "Hi there! I'm your ScienceBridge assistant. I can help you find information about patents, research, and innovations in life sciences. How can I help?",
        "Greetings! I specialize in life sciences and medical technology information. What would you like to know about?",
        "Hello! Welcome to ScienceBridge. I'm here to help you discover technologies, research, and innovations. What interests you?"
    ]
    
    # Personalized greetings if user context is available
    if user_context and user_context.get('name'):
        name = user_context.get('name', '')
        role = user_context.get('role', '').lower()
        
        personalized_greetings = [
            f"Hello {name}! I'm here to help you explore life sciences and medical device technologies. What can I assist you with today?",
            f"Hi {name}! I'm your ScienceBridge assistant. I can help you find information about patents, research, and innovations in life sciences. How can I help?",
            f"Greetings {name}! I specialize in life sciences and medical technology information. What would you like to know about?",
            f"Hello {name}! Welcome to ScienceBridge. I'm here to help you discover technologies, research, and innovations. What interests you?"
        ]
        
        # Add role-specific greetings
        if role == 'investor':
            personalized_greetings.extend([
                f"Hello {name}! I'm here to help you identify promising investment opportunities in life sciences and medical technologies. What market areas interest you?",
                f"Hi {name}! I can help you analyze the commercial potential and market opportunities in medical innovations. What would you like to explore?"
            ])
        elif role == 'researcher':
            personalized_greetings.extend([
                f"Hello {name}! I'm here to help you discover cutting-edge research and collaboration opportunities in life sciences. What research areas are you working on?",
                f"Hi {name}! I can help you find relevant patents, research trends, and academic partnerships. What scientific questions can I help answer?"
            ])
        elif role == 'entrepreneur':
            personalized_greetings.extend([
                f"Hello {name}! I'm here to help you identify innovative opportunities and market gaps in life sciences. What business ideas are you exploring?",
                f"Hi {name}! I can help you discover emerging technologies and commercialization opportunities. What innovation areas interest you?"
            ])
        
        return random.choice(personalized_greetings)
    
    return random.choice(base_greetings)

def get_filtered_content_response() -> str:
    """Response for filtered/inappropriate content"""
    return "I'm designed to help with life sciences and medical device technologies. Please ask questions related to research, patents, innovations, or therapeutic developments in these fields."

def get_general_response(query: str) -> str:
    """Generate general responses for simple questions"""
    query_lower = query.lower()
    
    if "what" in query_lower and ("do" in query_lower or "are" in query_lower):
        return "I'm ScienceBridge AI, specialized in helping you discover life sciences and medical device technologies, patents, and research innovations. I can search our database of technology opportunities and provide current information from the web."
    
    if "how" in query_lower and "work" in query_lower:
        return "I work by analyzing your questions and routing them to the most appropriate information source - either our specialized database of patents and research, or current web information. I focus on life sciences and medical technologies."
    
    return "I'm here to help you with questions about life sciences, medical devices, therapeutic technologies, patents, and research. Please feel free to ask about specific technologies, treatments, or innovations you're interested in."