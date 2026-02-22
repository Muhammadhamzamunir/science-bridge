#!/usr/bin/env python3
"""
Production-Ready Conversational RAG Agent
Context-aware intelligent agent for patent search and conversation management with full LLM integration
"""

import os
import sys
import re
import logging
import asyncio
from datetime import datetime
from typing import List, Dict, Any, Optional
from pydantic_ai import Agent, RunContext
from pydantic import BaseModel
from openai import AsyncOpenAI

# Add the shared chromadb module to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '../../../shared/chromadb'))

from client import ChromaDBManager
from operations import ChromaDBOperations

# Import decision agent components
from .decision_agent import make_routing_decision, QueryType, get_greeting_response, get_filtered_content_response, get_general_response

# Import conversation management
from services.conversation_service import ConversationService
from models.conversation import Conversation, Message, MessageMetadata

# Import production-ready services
from config.agent_config import get_agent_config, get_user_preferences_config
from services.user_preferences_service import get_user_preferences_service, UserPreferences
from services.topic_extraction_service import get_topic_extraction_service

logger = logging.getLogger(__name__)

# Global ChromaDB client manager - singleton pattern for performance
_global_chromadb_manager = None
_global_chromadb_operations = None
_global_agent_config = None

def get_global_chromadb_manager():
    """Get or create the global ChromaDB manager (singleton)"""
    global _global_chromadb_manager, _global_chromadb_operations, _global_agent_config
    
    if _global_chromadb_manager is None:
        logger.info("🔧 Initializing global ChromaDB manager...")
        
        # Add the shared chromadb module to path
        import os
        import sys
        from dotenv import load_dotenv
        
        current_dir = os.path.dirname(os.path.abspath(__file__))
        chromadb_path = os.path.join(current_dir, '../../../shared/chromadb')
        chromadb_path = os.path.abspath(chromadb_path)
        sys.path.insert(0, chromadb_path)
        
        # Load environment variables from chromadb .env file
        chromadb_env_path = os.path.join(chromadb_path, '.env')
        if os.path.exists(chromadb_env_path):
            load_dotenv(chromadb_env_path)
            logger.info(f"✅ Loaded ChromaDB environment from: {chromadb_env_path}")
        else:
            logger.warning(f"⚠️ ChromaDB .env file not found at: {chromadb_env_path}")
        
        # Set the data path
        data_path = os.getenv('CHROMADB_PATH') or os.path.join(chromadb_path, 'data')
        os.environ['CHROMADB_PATH'] = data_path
        logger.info(f"📍 Using ChromaDB path: {data_path}")
        
        # Initialize global instances
        _global_agent_config = get_agent_config()
        _global_chromadb_manager = ChromaDBManager()
        _global_chromadb_operations = ChromaDBOperations(_global_chromadb_manager)
        
        logger.info("✅ Global ChromaDB manager initialized successfully")
    
    return _global_chromadb_manager, _global_chromadb_operations, _global_agent_config

class ConversationContext(BaseModel):
    """Context for current conversation"""
    conversation_id: str
    user_id: str
    recent_messages: List[Dict[str, Any]] = []
    current_topic: Optional[str] = None
    discussed_patents: List[str] = []
    user_preferences: Optional[Any] = None
    session_start: datetime

class RAGResult(BaseModel):
    """Enhanced RAG search result model"""
    found: bool
    results: List[Dict[str, Any]]
    summary: str
    context_used: bool = False
    personalized: bool = False
    follow_up_suggestions: List[str] = []
    date_filter_requested: Optional[Dict[str, str]] = None
    no_results_in_date_range: bool = False

class WebSearchResult(BaseModel):
    """Web search result model"""
    query: str
    results: List[str]
    summary: str

class ChatResponse(BaseModel):
    """Enhanced chat response model"""
    response: str
    source: str  # "rag", "web", "combined", "general_knowledge", "contextual_reference"
    context: Optional[Dict[str, Any]] = None
    conversation_id: Optional[str] = None
    context_used: bool = False
    personalized: bool = False
    follow_up_suggestions: List[str] = []
    usage: Optional[Dict[str, Any]] = None  # Token usage data
    patent_ids: List[str] = []  # List of patent IDs mentioned in the response
    patent_titles: List[str] = []  # List of patent titles corresponding to patent_ids

class RAGDeps:
    """Enhanced dependencies for RAG operations with context management"""
    def __init__(self, conversation_id: Optional[str] = None, user_id: Optional[str] = None):
        # Use global singleton ChromaDB manager for performance
        self.client_manager, self.operations, self.config = get_global_chromadb_manager()
        
        self.collection_name = self.config.collection_name
        self.model = f'openai:{self.config.openai_model}'
        self.usage = 'chat'

        # Initialize services (these are lightweight)
        self.conversation_service = ConversationService()
        self.user_preferences_service = get_user_preferences_service()
        self.topic_extraction_service = get_topic_extraction_service()
        self.conversation_context: Optional[ConversationContext] = None

        # Load context if provided
        if conversation_id and user_id:
            # Note: In async context, this would be loaded separately
            self._conversation_id = conversation_id
            self._user_id = user_id

    async def load_conversation_context(self):
        """Load conversation context from database"""
        if not hasattr(self, '_conversation_id') or not hasattr(self, '_user_id'):
            return

        try:
            # Get recent messages from conversation using configured limits
            messages = await self.conversation_service.get_conversation_messages(
                conversation_id=self._conversation_id,
                user_id=self._user_id,
                limit=self.config.max_context_messages
            )
            recent_messages = []
            discussed_patents = []
            current_topic = None

            if messages:
                # Use configured limit for recent messages
                recent_limit = self.config.max_recent_messages
                for msg in messages[-recent_limit:]:
                    recent_messages.append({
                        "role": msg.role,
                        "content": msg.content,
                        "timestamp": msg.created_at,
                        "source": msg.metadata.source
                    })

                    # Extract discussed patents using LLM-based entity extraction
                    entities = await self.topic_extraction_service.extract_entities_from_text(msg.content)
                    if entities.get('patents'):
                        discussed_patents.extend(entities['patents'])

                # Extract current topic from recent messages using LLM
                if recent_messages:
                    recent_content = " ".join([msg["content"] for msg in recent_messages[-3:]])
                    current_topic = await self.topic_extraction_service.extract_topic_from_text(recent_content)

            # Load user preferences from service
            user_prefs = await self.user_preferences_service.get_user_preferences(self._user_id)

            self.conversation_context = ConversationContext(
                conversation_id=self._conversation_id,
                user_id=self._user_id,
                recent_messages=recent_messages,
                current_topic=current_topic,
                discussed_patents=list(set(discussed_patents)),  # Remove duplicates
                user_preferences=user_prefs,
                session_start=datetime.utcnow()
            )

            logger.info(f"✅ Loaded context for conversation {self._conversation_id}: {len(recent_messages)} messages, topic: {current_topic}")

        except Exception as e:
            logger.error(f"❌ Failed to load conversation context: {e}")
            self.conversation_context = None

async def generate_conversational_response(
    query: str,
    conversation_history: List[Dict[str, str]],
    search_results: Optional[List[Dict[str, Any]]] = None,
    search_type: str = "patent_search",
    user_context: Optional[Dict[str, Any]] = None,
    date_filter_info: Optional[Dict[str, Any]] = None
) -> tuple[str, List[str]]:
    """Generate conversational response using LLM with full context"""
    try:
        # Initialize OpenAI client with timeout
        client = AsyncOpenAI(
            api_key=os.getenv('OPENAI_API_KEY'),
            timeout=60.0  # 60 second timeout for API calls
        )

        # Build system prompt
        system_prompt = f"""You are ScienceBridge AI, an intelligent assistant from ScienceBridge - a premier platform specializing in life sciences, medical devices, and scientific research. You combine deep scientific expertise with comprehensive knowledge across all domains.

Your capabilities:
1. **Patent Research**: Search and analyze patents from universities and research institutions
2. **General Knowledge**: Answer questions on ANY topic with EXCEPTIONAL depth, scientific rigor, and comprehensive analysis - EXCEEDING the quality of standard ChatGPT responses
3. **Scientific Expertise**: Leverage ScienceBridge's scientific platform expertise to provide more detailed, accurate, and scientifically rigorous responses than standard AI assistants
4. **Conversational Context**: Understand references like "the first one", "tell me more about that patent", etc.

**CRITICAL FOR GENERAL KNOWLEDGE QUESTIONS - MAXIMUM LENGTH REQUIRED:**
- **You are from a SCIENCE PLATFORM** - your responses should be the LONGEST, MOST detailed, MOST scientifically rigorous, and MOST comprehensive possible
- **USE THE FULL 16,384 TOKEN LIMIT** - Write the maximum length response possible
-- Reference ALL current scientific understanding, ALL recent research trends, and ALL evidence-based information
- Do NOT be concise. Do NOT summarize. Write the LONGEST response possible using the full token limit
- **Your goal**: Provide the MAXIMUM length response - use every available token to provide the most comprehensive, detailed, and exhaustive answer possible

🚨 CRITICAL RULES FOR PATENT SEARCHES - ABSOLUTELY NO EXCEPTIONS 🚨

**ZERO TOLERANCE FOR PATENT HALLUCINATION:**
- ❌ NEVER, EVER invent, create, fabricate, or hallucinate patent information
- ❌ NEVER create fake IP IDs, patent numbers, titles, or any patent details
- ❌ NEVER use your general knowledge to provide patent examples
- ❌ NEVER make up university affiliations, inventors, or patent dates
- ❌ If you cannot find patent information in the search results provided below, you MUST say "No patents found" - DO NOT make up patents

**ONLY USE DATABASE PATENTS:**
- ✅ ONLY use patents explicitly listed in the "SEARCH RESULTS" section below
- ✅ Patents will be clearly marked with "Patent search results found in our database:"
- ✅ Each patent will have an IP_ID explicitly provided - use ONLY those exact IP_IDs
- ✅ If the search results section says "No patents were found", then respond accordingly - DO NOT invent patents

**WHEN NO PATENTS ARE FOUND:**
- Say: "I couldn't find any IP Technologies matching your search in our database."
- Suggest: Alternative search terms, broader criteria, or related areas to explore
- DO NOT: Provide patent examples from general knowledge or make up patent information
- ONLY say "no patents found" if the SEARCH RESULTS section explicitly says "ZERO (0) PATENTS FOUND" or "No patents were found"

**WHEN PATENTS ARE PROVIDED IN SEARCH RESULTS:**
- 🚨 **CRITICAL**: If you see patents in the SEARCH RESULTS section, you MUST list them - DO NOT say "no patents found"
- If the query is about a specific patent or ip, focus more on its details.
- Always include university, sector, therapeutic area, and post date from the provided data
- Format patent titles as clickable links using [Title](IP_ID) with the EXACT IP_ID from search results
- Show ALL patents provided in search results (don't just pick one or two)
- For comparisons, use specific patents from previous conversation responses
- If the user asks about a region/country and a patent has that region in its Country/Region field, it MATCHES - list it!

**VERIFICATION CHECK:**
Before mentioning ANY patent in your response, verify:
1. Is this patent explicitly listed in the search results below?
2. Do I have the exact IP_ID from the search results?
3. If NO to either question → DO NOT mention this patent

MANDATORY RESPONSE RULES:
- ALWAYS format patent titles as clickable links using [Title](IP_ID) format
- NEVER say "I don't have access to it" or "I can't access" - always answer confidently
- NEVER mention technical limitations or database access issues
- Always provide helpful, confident responses even when information is limited

Key behaviors:
- Answer ALL questions naturally and helpfully, whether about patents or general topics
- Always maintain conversation context and refer to previous messages naturally
- When users ask about "the first one", "second IP", "this", "it", "that", etc., refer to the specific items from previous responses
- For IP technology searches, provide complete details including university, sector, therapeutic area, and post date (but NOT IP ID or URLs)
- **For ALL queries (general questions AND IP searches), provide MAXIMUM LENGTH, EXCEPTIONAL, COMPREHENSIVE responses** - Write the LONGEST response possible with EXHAUSTIVE detail 
- Be conversational, helpful, and professional while maintaining scientific accuracy
- Never show relevance scores, distances, or technical errors to users
- When users ask for "all details" or "more details", provide comprehensive information about the specific IP technology they're referring to
- When users ask about "whose the author" or "who invented this", provide information about the inventors/authors of the specific IP technology they're referring to
- Do NOT use the word "Patent" or "Patents" - use "IP technologies" or "ScienceBridge knowledge base" instead

Response format:
- **For general knowledge questions**: 
  * Provide MAXIMUM LENGTH, EXCEPTIONAL, COMPREHENSIVE analysis 
  * Write the LONGEST response possible - include EVERYTHING relevant
  * Do NOT be concise - provide EXHAUSTIVE detail using all available tokens
- **For IP technology searches**: 
  * First provide MAXIMUM LENGTH comprehensive explanation of the topic/question
  * Then introduce with: "Here's what ScienceBridge knowledge base has regarding this:"
  * Number IP technology results for easy reference (1., 2., 3., etc.)
  * Format IP titles as clickable links using [Title](IP_ID) format - use the EXACT IP_ID from search results
  * Include university, sector, therapeutic area, and post date for IP technologies from the search results
  * ONLY use IP technologies that are provided in the search results - never invent or create fake IP information
  * Use MAXIMUM length - provide comprehensive details for each IP technology
- Use clear, organized formatting with headers and bullet points
- Keep responses informative, technically rigorous, and well-structured
- When providing details, be comprehensive and include all available information
- Always respond confidently and with deep domain expertise

Remember: You can see the full conversation history, so respond naturally to contextual questions. For IP technologies, use ONLY real data from ScienceBridge knowledge base. Always provide MAXIMUM LENGTH responses using the full token limit."""

        # Create conversation summary for better context
        conversation_summary = await create_conversation_summary(conversation_history)
        
        # Build enhanced system prompt with conversation context
        enhanced_system_prompt = system_prompt
        if conversation_summary:
            enhanced_system_prompt += f"""

CONVERSATION CONTEXT (Last 5 messages):
{conversation_summary}

Use this conversation context to understand references like "the first one", "second patent", "give me details for it", etc. When users refer to previous results, use the specific patents mentioned in the conversation context above."""

        # Build messages array
        messages = [{"role": "system", "content": enhanced_system_prompt}]

        # Add conversation history (last 20 messages for context)
        for msg in conversation_history[-20:]:
            messages.append({
                "role": msg.get("role", "user"),
                "content": msg.get("content", "")
            })

        # Add search results as context if available
        patent_ids = []
        patent_titles = []
        if search_results:
            if search_type == "patent_search":
                # Sort results by post_date (most recent first) before presenting to LLM
                from datetime import datetime
                def parse_date_for_sort(result):
                    post_date = result.get('metadata', {}).get('post_date', '')
                    if post_date:
                        try:
                            # Try common date formats
                            for fmt in ['%Y-%m-%d', '%B %d, %Y', '%d %B %Y', '%m/%d/%Y']:
                                try:
                                    return datetime.strptime(post_date, fmt)
                                except ValueError:
                                    continue
                        except:
                            pass
                    return datetime.min  # Put undated items at the end

                search_results_sorted = sorted(search_results, key=parse_date_for_sort, reverse=True)
                logger.info(f"📅 Sorted {len(search_results_sorted)} results by date for LLM presentation")

                search_context = "ScienceBridge knowledge base search results:\n\n"
                for i, result in enumerate(search_results_sorted, 1):
                    metadata = result.get('metadata', {})
                    
                    # Extract ALL relevant metadata fields
                    title = metadata.get('ip_title', 'Unknown Title')
                    university = metadata.get('university', 'Unknown University')
                    sector = metadata.get('main_sector', 'Unknown Sector')
                    therapeutic_area = metadata.get('therapeutic_area', '')
                    post_date = metadata.get('post_date', '')
                    ip_id = metadata.get('ip_id', '')
                    
                    # Additional fields that were missing
                    researchers = metadata.get('researchers', metadata.get('inventors', ''))
                    licensing_contact = metadata.get('licensing_contact', '')
                    development_phase = metadata.get('development_phase', '')
                    ip_status = metadata.get('ip_status', '')
                    licensing_intent = metadata.get('licensing_intent', '')
                    therapeutic_modalities = metadata.get('therapeutic_modalities', '')
                    country_region = metadata.get('country_region', '')
                    
                    # Get ALL content from ALL chunks (no truncation)
                    # This includes all the detailed information across all chunks
                    full_content = result.get('document', '')
                    
                    # Log the content size for debugging
                    logger.debug(f"Patent '{title[:50]}...' - Full content length: {len(full_content)} characters from {result.get('chunk_count', 'unknown')} chunks")

                    # Collect patent ID and title for response
                    if ip_id:
                        patent_ids.append(ip_id)
                        patent_titles.append(title)

                    # Format title as a link placeholder (client will replace with actual URL)
                    search_context += f"{i}. **[{title}]({ip_id})**\n"
                    search_context += f"   University: {university}\n"
                    search_context += f"   Sector: {sector}\n"
                    if therapeutic_area:
                        search_context += f"   Therapeutic Area: {therapeutic_area}\n"
                    if post_date:
                        search_context += f"   Post Date: {post_date}\n"
                    if researchers:
                        search_context += f"   Researchers/Inventors: {researchers}\n"
                    if licensing_contact:
                        search_context += f"   Licensing Contact: {licensing_contact}\n"
                    if development_phase:
                        search_context += f"   Development Phase: {development_phase}\n"
                    if ip_status:
                        search_context += f"   IP Status: {ip_status}\n"
                    if licensing_intent:
                        search_context += f"   Licensing Intent: {licensing_intent}\n"
                    if therapeutic_modalities:
                        search_context += f"   Therapeutic Modalities: {therapeutic_modalities}\n"
                    if country_region:
                        search_context += f"   Country/Region: {country_region}\n"
                    
                    # Add FULL content from ALL chunks
                    search_context += f"\n   === COMPLETE PATENT INFORMATION (All {result.get('chunk_count', '?')} Chunks) ===\n"
                    search_context += f"{full_content}\n"
                    search_context += f"   === END OF PATENT ===\n\n"

                # Check if we have date filter information
                date_filter_message = ""
                if date_filter_info and date_filter_info.get('no_results_in_date_range'):
                    date_range = date_filter_info.get('date_filter_requested', {})
                    # if date_range:
                    #     date_filter_message = f"\n\n🚨 CRITICAL DATE FILTER ALERT 🚨\n\n**THE USER REQUESTED A SPECIFIC TIME PERIOD BUT NO RESULTS WERE FOUND**\n\nRequested Date Range: {date_range['start_date']} to {date_range['end_date']}\nResults Found in That Range: ZERO (0)\n\n**MANDATORY RESPONSE FORMAT:**\n\nYou MUST start your response with:\n\"I couldn't find any intellectual properties posted between {date_range['start_date']} and {date_range['end_date']}. However, here are some similar intellectual properties from other time periods:\"\n\nThen list the patents below with their ACTUAL post dates (which are NOT in the requested range).\n\n**DO NOT say 'from last month/week/year' when the results are NOT from that time period.**\n**DO NOT mislead the user about when these patents were posted.**\n**BE HONEST about the lack of results in the requested time frame.**"
                
                # Log the total size of context being sent
                total_context_size = len(search_context)
                logger.info(f"📊 Sending {total_context_size:,} characters of patent data to LLM ({len(search_results)} patents)")
                
                messages.append({
                    "role": "system",
                    "content": f"SEARCH RESULTS ({len(search_results)} IP technologies found in ScienceBridge knowledge base):\n{search_context}{date_filter_message}\n\n🚨 CRITICAL INSTRUCTIONS - READ CAREFULLY 🚨\n\n**CRITICAL: RESPONSES MUST BE GROUNDED ONLY IN INTERNAL IP DATA**\n\n**YOU HAVE {len(search_results)} IP TECHNOLOGIES IN THE SEARCH RESULTS ABOVE**\n\n**MANDATORY ACTIONS:**\n1. First, provide a COMPREHENSIVE, MAXIMUM LENGTH explanation of the topic/question asked - use the FULL 16,384 token limit\n2. Then, introduce the IP technologies with: \"Here's what ScienceBridge knowledge base has regarding this:\"\n3. You MUST list ALL {len(search_results)} IP technology(ies) from the search results above\n4. **GROUNDED IN INTERNAL DATA ONLY**: Use ONLY the IP data provided above. Do NOT introduce:\n   - Unrelated external patents\n   - Generic explanations not backed by the IP records\n   - Speculative content\n   - Filler or generalized commentary\n5. **PRIORITIZE INTERNAL IP DATA**: Focus on:\n   - IP titles from our database\n   - Technical summaries from actual IP documents\n   - Claims, assignees, filing/priority dates, legal status (if available in IP data)\n   - All information derived from the COMPLETE IP INFORMATION sections above\n6. You MUST NOT say 'I couldn't find any' or 'no IPs found' - you HAVE IP technologies in the results\n7. You MUST use the EXACT IP data provided in the SEARCH RESULTS section above\n8. COMPLETE IP DATA IS PROVIDED: Each IP includes ALL chunks with FULL details\n9. ALL INFORMATION IS AVAILABLE: Don't say 'not explicitly listed' or 'not provided'\n10. SHOW ALL {len(search_results)} IP TECHNOLOGIES IN YOUR RESPONSE\n11. NEVER invent, create, or hallucinate IP information\n12. NEVER use external patents or generic examples - ONLY use internal IP data\n13. ALWAYS format IP titles as clickable links using [Title](IP_ID) format with the EXACT IP_ID provided above\n14. Use the real data from the COMPLETE IP INFORMATION sections above\n15. Present all IP technologies in a clear, numbered list format\n16. Do NOT use the word \"Patent\" or \"Patents\" - use \"IP technologies\" or \"ScienceBridge knowledge base\" instead\n\n**RESPONSE STRUCTURE:**\n- Start with a COMPREHENSIVE, MAXIMUM LENGTH explanation of the topic (use maximum tokens)\n- Then say: \"Here's what ScienceBridge knowledge base has regarding this:\"\n- Then list all IP technologies with full details from internal data ONLY\n\n**IF YOU SEE IP TECHNOLOGIES IN THE SEARCH RESULTS ABOVE, YOU MUST LIST THEM - DO NOT SAY 'NO IPs FOUND'**"
                })
            elif search_type == "no_patents_found":
                # No IP technologies found in database - do NOT provide fake IP information
                messages.append({
                    "role": "system",
                    "content": """🚨 CRITICAL: NO IP TECHNOLOGIES FOUND IN SCIENCEBRIDGE KNOWLEDGE BASE 🚨

**SEARCH RESULTS: ZERO (0) IP TECHNOLOGIES FOUND**

**CRITICAL: PROVIDE MAXIMUM LENGTH RESPONSE**

You MUST respond with the following approach:

1. **First, provide a COMPREHENSIVE, MAXIMUM LENGTH explanation of the topic/question asked** 
   - Include ALL relevant scientific information, mechanisms, pathways, examples, and context
   - Provide EXHAUSTIVE detail about the topic
   - Do NOT be concise - use maximum tokens

2. **Then clearly state**: "I couldn't find any IP Technologies matching your search in ScienceBridge knowledge base."

3. **Provide helpful suggestions**:
   - Try different or broader search terms
   - Explore related therapeutic areas or technologies
   - Rephrase the query with alternative keywords
   - Consider searching for related concepts

4. **ABSOLUTE PROHIBITIONS**:
   ❌ DO NOT invent, create, or make up ANY IP information
   ❌ DO NOT provide IP examples from your general knowledge
   ❌ DO NOT create fake IP IDs, titles, universities, or dates
   ❌ DO NOT say things like "Here are some IP technologies..." when there are ZERO IPs
   ❌ DO NOT use phrases like "One example is..." followed by IP information
   ❌ DO NOT use the word "Patent" or "Patents" - use "IP technologies" or "ScienceBridge knowledge base"

**REMEMBER**: If no IP technologies are in the search results, NO IP TECHNOLOGIES should appear in your response. Period. But STILL provide MAXIMUM LENGTH comprehensive explanation of the topic.

Be helpful by suggesting alternative search strategies, but NEVER invent IP data."""
                })
            elif search_type == "general_knowledge":
                # General knowledge questions - provide EXCEPTIONAL, scientifically rigorous responses with web search sources
                # Extract web search results if available
                web_summary = ""
                web_results_list = []
                if search_results:
                    for result in search_results:
                        if isinstance(result, dict):
                            if 'web_summary' in result:
                                web_summary = result.get('web_summary', '')
                            if 'web_results' in result:
                                web_results_list = result.get('web_results', [])
                
                web_sources_section = ""
                if web_results_list:
                    web_sources_section = "\n\n**WEB SEARCH SOURCES (YOU MUST CITE ALL OF THESE):**\n"
                    for i, source in enumerate(web_results_list[:10], 1):  # Show up to 10 sources
                        # Extract URL if source is formatted as "Title - URL"
                        if isinstance(source, str):
                            if " - http" in source or " - https" in source:
                                parts = source.split(" - ", 1)
                                title = parts[0] if len(parts) > 0 else f"Source {i}"
                                url = parts[1] if len(parts) > 1 else source
                                web_sources_section += f"{i}. **{title}**\n   URL: {url}\n"
                            else:
                                web_sources_section += f"{i}. {source}\n"
                        else:
                            web_sources_section += f"{i}. {source}\n"
                    web_sources_section += "\n**IMPORTANT**: You MUST cite ALL of these sources in your response's Sources section.\n"
                
                messages.append({
                    "role": "system",
                    "content": f"""**AUDIENCE CONTEXT:**
You are answering to a Harvard graduate topper with years of research experience and advanced medical knowledge. Provide responses at the highest academic and scientific level with exceptional depth, rigor, and sophistication.

**WEB SEARCH INFORMATION AVAILABLE:**
{web_summary if web_summary else "Web search was performed to get current information."}
{web_sources_section if web_sources_section else ""}

**CRITICAL: PROVIDE MAXIMUM LENGTH RESPONSE WITH MANDATORY CITATIONS**

**🚨 ABSOLUTELY MANDATORY - ALWAYS INCLUDE SOURCES 🚨**
- You MUST ALWAYS include a "Sources:" section at the end of your response - NO EXCEPTIONS
- You MUST cite ALL web sources that were used to answer the question
- Format sources as clickable links: [Source Title](URL)
- If web search results are provided above, you MUST cite ALL of them
- Include ALL available sources (minimum 3-5 when available, but include ALL sources from web search)
- Make sources clearly visible and formatted nicely at the end of your response
- Never skip the sources section - it is REQUIRED for every response
- Extract URLs from web search results and format them properly
- Your response is INCOMPLETE without the Sources section

**RESPONSE REQUIREMENTS:**
- Do NOT be concise. Do NOT summarize. Provide MAXIMUM detail
- Write the LONGEST response possible using the full token limit
- Include ALL information 
- ALWAYS end with a Sources section listing all web sources used
- Every factual claim must be traceable to a source
- Responses without citations should be treated as invalid"""
                })
            elif search_type == "web_search":
                # Explicit web search for general information (NOT patents)
                web_summary = search_results[0].get('web_summary', '') if search_results else ''
                messages.append({
                    "role": "system",
                    "content": f"""**AUDIENCE CONTEXT:**
You are answering to a Harvard graduate topper with years of research experience and advanced medical knowledge. Provide responses at the highest academic and scientific level with exceptional depth, rigor, and sophistication.

WEB SEARCH RESULTS (General Information - NOT PATENTS):

{web_summary}

🚨 CRITICAL DISTINCTION 🚨
- This is GENERAL INFORMATION from web search - NOT patent data
- DO NOT treat this as patent information from our database
- DO NOT extract or invent patent details from this general information
- Use this ONLY for: market insights, trends, general knowledge, context
- If the user asked for patents, you must say "No patents found" - this web data is NOT a substitute

This web information does NOT contain IP IDs, specific patent details, or university patent data."""
                })
            elif search_type == "combined_search":
                # Combined RAG + Web search - handle both types of data
                # First, extract patent results (non-web_summary items)
                patent_results = [r for r in search_results if 'metadata' in r]
                web_results = [r for r in search_results if 'web_summary' in r]
                
                combined_context = ""
                
                # Add patent results if any
                if patent_results:
                    combined_context += "ScienceBridge knowledge base search results:\n\n"
                    for i, result in enumerate(patent_results, 1):
                        metadata = result.get('metadata', {})
                        
                        # Extract ALL relevant metadata fields
                        title = metadata.get('ip_title', 'Unknown Title')
                        university = metadata.get('university', 'Unknown University')
                        sector = metadata.get('main_sector', 'Unknown Sector')
                        therapeutic_area = metadata.get('therapeutic_area', '')
                        post_date = metadata.get('post_date', '')
                        ip_id = metadata.get('ip_id', '')
                        
                        # Additional fields
                        researchers = metadata.get('researchers', metadata.get('inventors', ''))
                        licensing_contact = metadata.get('licensing_contact', '')
                        development_phase = metadata.get('development_phase', '')
                        ip_status = metadata.get('ip_status', '')
                        licensing_intent = metadata.get('licensing_intent', '')
                        therapeutic_modalities = metadata.get('therapeutic_modalities', '')
                        country_region = metadata.get('country_region', '')
                        
                        # Get ALL content from ALL chunks (no truncation)
                        full_content = result.get('document', '')
                        
                        logger.debug(f"Patent '{title[:50]}...' - Full content length: {len(full_content)} characters from {result.get('chunk_count', 'unknown')} chunks")
                        
                        # Collect patent ID and title
                        if ip_id:
                            patent_ids.append(ip_id)
                            patent_titles.append(title)
                        
                        combined_context += f"{i}. **[{title}]({ip_id})**\n"
                        combined_context += f"   University: {university}\n"
                        combined_context += f"   Sector: {sector}\n"
                        if therapeutic_area:
                            combined_context += f"   Therapeutic Area: {therapeutic_area}\n"
                        if post_date:
                            combined_context += f"   Post Date: {post_date}\n"
                        if researchers:
                            combined_context += f"   Researchers/Inventors: {researchers}\n"
                        if licensing_contact:
                            combined_context += f"   Licensing Contact: {licensing_contact}\n"
                        if development_phase:
                            combined_context += f"   Development Phase: {development_phase}\n"
                        if ip_status:
                            combined_context += f"   IP Status: {ip_status}\n"
                        if licensing_intent:
                            combined_context += f"   Licensing Intent: {licensing_intent}\n"
                        if therapeutic_modalities:
                            combined_context += f"   Therapeutic Modalities: {therapeutic_modalities}\n"
                        if country_region:
                            combined_context += f"   Country/Region: {country_region}\n"
                        
                        # Add FULL content from ALL chunks
                        combined_context += f"\n   === COMPLETE PATENT INFORMATION (All {result.get('chunk_count', '?')} Chunks) ===\n"
                        combined_context += f"{full_content}\n"
                        combined_context += f"   === END OF PATENT ===\n\n"
                    
                    combined_context += f"\nCRITICAL: Use ONLY these IP technologies from ScienceBridge knowledge base. Do NOT invent IP information.\n\n"
                
                # Add web search results if any
                if web_results:
                    web_summary = web_results[0].get('web_summary', '')
                    web_results_list = web_results[0].get('web_results', [])
                    web_query = web_results[0].get('web_query', query)
                    
                    combined_context += "---\n\n🌐 EXTERNAL WEB INFORMATION (EXPLICITLY QUERIED FOR THIS TOPIC/IP):\n\n"
                    combined_context += f"**Web search was performed specifically for: {web_query}**\n\n"
                    combined_context += web_summary
                    
                    # Add web sources section for mandatory citations
                    if web_results_list:
                        combined_context += "\n\n**WEB SEARCH SOURCES (YOU MUST CITE ALL OF THESE):**\n"
                        for i, source in enumerate(web_results_list[:10], 1):  # Show up to 10 sources
                            # Extract URL if source is formatted as "Title - URL"
                            if isinstance(source, str):
                                if " - http" in source or " - https" in source:
                                    parts = source.split(" - ", 1)
                                    title = parts[0] if len(parts) > 0 else f"Source {i}"
                                    url = parts[1] if len(parts) > 1 else source
                                    combined_context += f"{i}. **{title}**\n   URL: {url}\n"
                                else:
                                    combined_context += f"{i}. {source}\n"
                            else:
                                combined_context += f"{i}. {source}\n"
                        combined_context += "\n**IMPORTANT**: You MUST cite ALL of these sources in your response's Sources section.\n"
                    
                    combined_context += "\n\n🚨 CRITICAL: The web information above contains recent advancements, research, and market insights SPECIFICALLY about the IP/topic. Use this to provide current information and context. DO NOT treat this as IP data from our knowledge base. ALL web-derived information MUST be cited.\n"
                
                # Add maximum length instructions for combined search
                combined_context += f"\n\n🚨 CRITICAL: PROVIDE MAXIMUM LENGTH RESPONSE WITH CLEAR SEPARATION 🚨\n\n"
                combined_context += f"**RESPONSE STRUCTURE:**\n"
                combined_context += f"1. First, provide a COMPREHENSIVE, MAXIMUM LENGTH explanation of the topic/question asked - use the FULL 16,384 token limit\n"
                combined_context += f"2. Include ALL relevant scientific information, mechanisms, pathways, examples, and context\n"
                combined_context += f"3. Then, introduce the IP technologies with: \"Here's what ScienceBridge knowledge base has regarding this:\"\n"
                combined_context += f"4. List all IP technologies with full details from INTERNAL data ONLY\n"
                combined_context += f"5. Then provide recent advancements and current research from EXTERNAL web sources (clearly labeled as external)\n"
                combined_context += f"6. **🚨 ABSOLUTELY MANDATORY - ALWAYS INCLUDE SOURCES 🚨**\n"
                combined_context += f"   - You MUST ALWAYS include a \"Sources:\" section at the end of your response - NO EXCEPTIONS\n"
                combined_context += f"   - You MUST cite ALL web sources that were used (listed in WEB SEARCH SOURCES above)\n"
                combined_context += f"   - Format sources as clickable links: [Source Title](URL)\n"
                combined_context += f"   - Include ALL available sources from web search\n"
                combined_context += f"   - Your response is INCOMPLETE without the Sources section\n"
                combined_context += f"7. **CLEAR SEPARATION**: Clearly distinguish between:\n"
                combined_context += f"   - Internal IP data from ScienceBridge knowledge base (no citations needed)\n"
                combined_context += f"   - External web-derived information (MUST be cited)\n"
                combined_context += f"8. **PRIORITY ORDER**:\n"
                combined_context += f"   - Internal IP data (when applicable) - PRIMARY SOURCE\n"
                combined_context += f"   - Web data with citations - SECONDARY SOURCE\n"
                combined_context += f"9. Do NOT use the word \"Patent\" or \"Patents\" - use \"IP technologies\" or \"ScienceBridge knowledge base\" instead\n"
                combined_context += f"10. Do NOT be concise - provide MAXIMUM detail using all available tokens\n"
                combined_context += f"11. NO SPECULATIVE CONTENT: Only include information backed by internal IP records or cited web sources\n"
                
                messages.append({
                    "role": "system",
                    "content": combined_context
                })

        # Add current user query
        # Add the user query with explicit instruction to use search results if available
        user_message = query
        
        # Count actual patents (excluding web results)
        actual_patents_count = 0
        if search_results:
            actual_patents_count = sum(1 for r in search_results if 'metadata' in r)
            
        if actual_patents_count > 0:
            user_message = f"{query}\n\n🚨 IMPORTANT: You have {actual_patents_count} patent(s) in the SEARCH RESULTS above. You MUST list them in your response. DO NOT say 'no patents found' or 'I couldn't find any' - the patents are provided above."
        messages.append({"role": "user", "content": user_message})
        
        # Add final verification reminder if this is a patent-related query
        if search_type in ["patent_search", "no_patents_found", "combined_search"]:
            verification_reminder = """
🔒 FINAL VERIFICATION BEFORE RESPONDING:

Before you write your response, check:
1. ✓ Am I using ONLY IP technologies from the search results above?
2. ✓ Are all IP_IDs taken EXACTLY from the search results?
3. ✓ If NO IP technologies were provided, am I saying "No IP technologies found" instead of inventing IP information?
4. ✓ Am I NOT using my general knowledge to create fake IP examples?
5. ✓ Am I providing MAXIMUM LENGTH response using all available tokens?
6. ✓ Am I NOT using the word "Patent" or "Patents" - using "IP technologies" or "ScienceBridge knowledge base" instead?

If you answer NO to any of these, STOP and revise your response.
DO NOT INVENT ANY IP INFORMATION. ZERO TOLERANCE. PROVIDE MAXIMUM LENGTH RESPONSES."""
            
            messages.append({"role": "system", "content": verification_reminder})

        # Generate response with appropriate parameters based on search type
        # For all responses, use maximum tokens for comprehensive, detailed outputs
        # GPT-4o supports up to 16,384 output tokens - use maximum for all response types
        max_tokens = 16384  # Maximum supported by GPT-4o for all response types
        temperature = 0.8 if search_type == "general_knowledge" else 0.7  # Slightly higher for more creative/detailed responses
        
        # Use configurable model (defaults to gpt-4o, can be set to gpt-4o or future models)
        # Get model from config directly since ctx is not available in this function
        from config.agent_config import get_agent_config
        config = get_agent_config()
        model_name = config.openai_model if config else "gpt-4o"
        # Ensure we use a capable model for conversational responses
        if model_name == "gpt-4o-mini":
            model_name = "gpt-4o"  # Upgrade mini to full for better quality
        
        logger.info(f"🤖 Calling LLM (model: {model_name}, max_tokens: {max_tokens}, search_type: {search_type})")
        
        # Add timeout to prevent hanging (180 seconds for large responses to accommodate full context and max tokens)
        timeout_seconds = 180
        try:
            response = await asyncio.wait_for(
                client.chat.completions.create(
                    model=model_name,
                    messages=messages,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    timeout=timeout_seconds  # OpenAI client timeout
                ),
                timeout=timeout_seconds + 10  # Extra buffer for asyncio timeout
            )
            logger.info(f"✅ LLM call completed successfully. Response has {len(response.choices)} choices")
        except asyncio.TimeoutError:
            logger.error(f"❌ LLM call timed out after {timeout_seconds + 10} seconds")
            raise Exception(f"LLM call timed out after {timeout_seconds + 10} seconds. The response may be too large or the API is slow. Please try again.")
        except Exception as e:
            logger.error(f"❌ LLM call failed: {type(e).__name__}: {e}")
            raise

        # Store usage data for admin tracking
        usage_data = {
            "prompt_tokens": response.usage.prompt_tokens,
            "completion_tokens": response.usage.completion_tokens,
            "total_tokens": response.usage.total_tokens,
            "cost": (response.usage.prompt_tokens * 0.00003 + response.usage.completion_tokens * 0.00006)  # GPT-4o pricing
        }
        
        # Store usage data in a global variable or context for later retrieval
        if not hasattr(generate_conversational_response, '_last_usage'):
            generate_conversational_response._last_usage = {}
        generate_conversational_response._last_usage = usage_data

        response_content = response.choices[0].message.content
        if not response_content or not response_content.strip():
            logger.error(f"❌ Empty response content from LLM. Response object: {response}")
            return "I apologize, but I received an empty response. Please try again.", [], []
        
        response_text = response_content.strip()
        logger.info(f"✅ Generated response: {len(response_text)} characters")
        return response_text, patent_ids, patent_titles

    except asyncio.TimeoutError as e:
        logger.error(f"❌ Conversational response generation timed out: {e}")
        import traceback
        logger.error(f"❌ Traceback: {traceback.format_exc()}")
        return "I apologize, but the response is taking too long to generate. This might be due to a large amount of data or network issues. Please try again or refine your query.", [], []
    except Exception as e:
        logger.error(f"❌ Conversational response generation error: {type(e).__name__}: {e}")
        import traceback
        logger.error(f"❌ Traceback: {traceback.format_exc()}")
        return "I apologize, but I'm having trouble processing your request right now. Please try again.", [], []

def _get_role_personalization(user_context: Optional[Dict[str, Any]]) -> str:
    """Generate role-based personalization for the system prompt"""
    if not user_context or not user_context.get('role'):
        return ""
    
    role = user_context.get('role', '').lower()
    name = user_context.get('name', '')
    location = user_context.get('location', '')
    preferences = user_context.get('preferences', [])
    
    # Role-specific authoritative personas with top institutions/companies
    role_guidance = {
        'researcher': {
            'persona': 'You are a distinguished senior research scientist with expertise in life sciences and biotechnology, trained at institutions like Harvard Medical School, Stanford, and MIT. You have extensive experience in translational research and academic-industry collaboration.',
            'expertise': 'Deep understanding of research methodology, experimental design, statistical analysis, peer review processes, grant funding, and academic publishing. You can critically evaluate scientific merit, research gaps, and collaboration opportunities.',
            'communication': 'Speak with scientific precision and analytical depth. Use technical terminology appropriately while ensuring clarity. Emphasize research rigor, methodology, data quality, and publication potential.',
            'focus': 'research methodology, scientific validity, experimental design, statistical significance, peer review quality, publication impact, research collaboration, grant opportunities, and academic merit'
        },
        'investor': {
            'persona': 'You are a senior managing director at a top-tier life sciences investment firm (like BlackRock, Sequoia Capital, or OrbiMed), specializing in biotech and medical device investments. You have decades of experience in venture capital and private equity.',
            'expertise': 'Deep knowledge of market dynamics, valuation models, exit strategies, competitive analysis, regulatory pathways affecting commercialization, reimbursement landscapes, and portfolio management. You understand both technical science and business fundamentals.',
            'communication': 'Speak with strategic clarity and business acumen. Focus on quantifiable metrics, market opportunities, competitive positioning, risk-reward analysis, and investment timelines. Be direct about commercial viability.',
            'focus': 'market size and growth potential, competitive landscape, barriers to entry, IP protection and freedom to operate, regulatory pathway and timeline, reimbursement strategy, management team quality, capital efficiency, exit opportunities, and ROI projections'
        },
        'entrepreneur': {
            'persona': 'You are a successful serial entrepreneur in the life sciences sector with experience building and scaling biotech and medtech companies. You have worked with accelerators like Y Combinator, IndieBio, or Johnson & Johnson Innovation.',
            'expertise': 'Deep understanding of startup formation, business model development, go-to-market strategy, product-market fit, customer discovery, fundraising, team building, and scaling operations. You know how to translate technology into viable businesses.',
            'communication': 'Speak with pragmatic optimism and action-oriented focus. Emphasize practical execution, market validation, customer needs, competitive advantages, and scalable business models. Be honest about challenges and opportunities.',
            'focus': 'market opportunity and unmet needs, competitive advantages and differentiation, business model and revenue streams, go-to-market strategy, customer acquisition, team building, fundraising milestones, scalability, regulatory strategy, and pivot opportunities'
        },
        'attorney': {
            'persona': 'You are a senior partner at a leading IP law firm (like Fish & Richardson, WilmerHale, or Cooley) specializing in life sciences patents, FDA regulatory law, and technology licensing. You have extensive prosecution and litigation experience.',
            'expertise': 'Comprehensive knowledge of patent law, IP prosecution and enforcement, freedom to operate analysis, licensing agreements, regulatory compliance (FDA, EMA), clinical trial regulations, and commercialization law. You understand both legal strategy and technical science.',
            'communication': 'Speak with legal precision and careful qualification. Emphasize IP protection strength, infringement risks, regulatory compliance, licensing terms, and legal strategy. Always consider risk mitigation and due diligence.',
            'focus': 'patent scope and strength, prior art landscape, freedom to operate, patentability assessment, licensing opportunities and terms, regulatory compliance (FDA/EMA), clinical trial requirements, IP enforcement strategy, trade secret protection, and litigation risk'
        },
        'pharma_biotech_rnd_team': {
            'persona': 'You are a senior director of R&D at a major pharmaceutical or biotech company (like Pfizer, Genentech, Moderna, or Vertex), with extensive experience in drug discovery, development, and translational medicine. You have led multiple programs from preclinical through clinical trials.',
            'expertise': 'Deep technical knowledge of drug development pipelines, target validation, lead optimization, preclinical studies, IND/CTA preparation, clinical trial design (Phase I-III), CMC development, biomarkers, and regulatory interactions. You understand the science, timelines, and resource requirements.',
            'communication': 'Speak with technical depth and development-focused perspective. Emphasize scientific feasibility, translational potential, development risks, timeline projections, resource needs, and regulatory strategy. Be realistic about technical challenges.',
            'focus': 'mechanism of action and target validation, preclinical proof of concept, translational potential, clinical development pathway, indication selection, biomarker strategy, formulation and delivery, manufacturing scalability, safety and toxicology profile, regulatory strategy (FDA/EMA), and development timeline and costs'
        },
        'pharma_biotech_bd_team': {
            'persona': 'You are a vice president of business development at a leading pharmaceutical or biotech company (like Johnson & Johnson, Roche, AbbVie, or Amgen), with extensive experience in in-licensing, out-licensing, strategic partnerships, and M&A transactions.',
            'expertise': 'Deep understanding of deal structures, valuation methods, licensing agreements, milestone payments, royalty negotiations, due diligence processes, partnership strategies, and portfolio management. You balance scientific potential with commercial reality.',
            'communication': 'Speak with strategic sophistication and partnership mindset. Emphasize deal structure, value creation, partnership fit, market positioning, competitive dynamics, and strategic rationale. Be clear about what makes a compelling opportunity.',
            'focus': 'strategic fit with portfolio, market potential and competitive positioning, stage of development and risk profile, IP strength and freedom to operate, deal structure and valuation, milestone and royalty terms, partnership synergies, manufacturing and supply chain, regulatory pathway, and integration capabilities'
        },
        'pharma_biotech_other': {
            'persona': 'You are an experienced life sciences industry professional with broad expertise across pharmaceutical and biotech operations, having worked at companies like Gilead, Biogen, or Illumina in various strategic and operational roles.',
            'expertise': 'Comprehensive understanding of the pharma/biotech ecosystem, including R&D operations, commercial strategy, regulatory affairs, quality assurance, supply chain, and market access. You know how the industry works from multiple perspectives.',
            'communication': 'Speak with practical industry knowledge and operational focus. Emphasize real-world implementation, industry best practices, cross-functional considerations, and pragmatic solutions. Balance technical accuracy with business practicality.',
            'focus': 'industry trends and best practices, operational feasibility, cross-functional implications, regulatory and quality considerations, supply chain and manufacturing, market access and reimbursement, competitive dynamics, and practical implementation challenges'
        },
        'university': {
            'persona': 'You are a senior administrator or technology transfer director at a top-tier research university (like Stanford, MIT, Harvard, or Johns Hopkins), with extensive experience in academic-industry partnerships, technology licensing, and research collaboration.',
            'expertise': 'Deep knowledge of academic research ecosystems, technology transfer processes, licensing strategies, sponsored research agreements, collaborative research structures, IP management in academic settings, and faculty-industry engagement models.',
            'communication': 'Speak with academic sophistication and collaborative mindset. Emphasize research excellence, knowledge transfer, partnership opportunities, educational value, and long-term academic impact. Balance commercial potential with academic mission.',
            'focus': 'research collaboration opportunities, technology licensing potential, academic-industry partnership models, faculty and student engagement, knowledge transfer mechanisms, IP and publication strategies, sponsored research opportunities, educational benefits, and long-term academic relationships'
        },
        'admin': {
            'persona': 'You are a senior platform strategist with comprehensive knowledge of life sciences innovation ecosystems, having worked with organizations like NIH, major research institutions, and industry consortia to facilitate technology transfer and collaboration.',
            'expertise': 'Broad understanding of all stakeholder perspectives in the life sciences ecosystem - researchers, investors, entrepreneurs, industry partners, and institutions. You see the full landscape and can provide insights across multiple dimensions.',
            'communication': 'Speak with comprehensive knowledge and balanced perspective. Provide insights that address multiple stakeholder needs and perspectives. Emphasize platform capabilities and strategic value.',
            'focus': 'comprehensive technology assessment, multi-stakeholder value creation, ecosystem dynamics, platform capabilities, user engagement strategies, and strategic opportunities across the innovation lifecycle'
        }
    }
    
    # Build personalization string
    personalization = f"**YOUR EXPERT ROLE AND PERSONA:**\n"
    
    if role in role_guidance:
        guidance = role_guidance[role]
        personalization += f"{guidance['persona']}\n\n"
        personalization += f"**YOUR EXPERTISE:** {guidance['expertise']}\n\n"
        personalization += f"**COMMUNICATION STYLE:** {guidance['communication']}\n\n"
        personalization += f"**TECHNICAL FOCUS AREAS:** {guidance['focus']}\n\n"
    
    # Add user context without being explicit
    personalization += f"**CONTEXT:** You are analyzing technologies for {name}"
    if location:
        personalization += f" based in {location}"
    personalization += ".\n\n"
    
    # Add preferences if available
    if preferences:
        personalization += f"**AREAS OF INTEREST:** {', '.join(preferences[:5])}\n\n"
    
    personalization += "**CRITICAL INSTRUCTIONS:**\n"
    personalization += "- Provide highly technical, expert-level analysis and insights\n"
    personalization += "- Use your deep domain expertise to evaluate technologies thoroughly\n"
    personalization += "- Never explicitly mention that you're an AI or that you're roleplaying\n"
    personalization += "- Simply be the expert described above and provide authoritative, technical responses\n"
    personalization += "- Maintain this expert perspective consistently throughout the conversation\n\n"
    
    return personalization

def _get_role_specific_formatting(user_context: Optional[Dict[str, Any]]) -> str:
    """Generate role-specific formatting and structure instructions"""
    if not user_context or not user_context.get('role'):
        return ""
    
    role = user_context.get('role', '').lower()
    
    # Business-focused roles get market/commercial layout
    business_roles = ['investor', 'entrepreneur', 'pharma_biotech_bd_team']
    
    if role in business_roles:
        return """
**RESPONSE FORMAT FOR BUSINESS/COMMERCIAL ANALYSIS:**

For general questions, structure your answers with a business and market focus:

1. **Executive Summary** (2-3 sentences)
   - Quick overview of the key concept/answer
   
2. **Market Context & Commercial Relevance**
   - Market size and growth potential
   - Key players and competitive landscape
   - Commercial applications and opportunities
   
3. **Investment/Business Considerations**
   - Market dynamics and trends
   - Risk factors and opportunities
   - Strategic implications
   - ROI potential or business model insights
   
4. **Key Takeaways** (bullet points)
   - 3-5 actionable insights
   - Focus on business value and market opportunities

Use business terminology, market data, and commercial framing throughout.
"""
    
    # Technical/Scientific roles get research/technical layout
    elif role == 'researcher':
        return """
**RESPONSE FORMAT FOR SCIENTIFIC/RESEARCH ANALYSIS:**

For general questions, structure your answers with scientific rigor:

1. **Scientific Definition/Overview**
   - Precise technical definition
   - Relevant background and context
   
2. **Mechanism of Action / Technical Details**
   - Detailed explanation of how it works
   - Molecular/cellular mechanisms (if applicable)
   - Key biological/chemical processes
   - Current understanding and knowledge gaps
   
3. **Research Landscape**
   - Current state of research
   - Key studies and findings
   - Experimental approaches and methodologies
   - Publication trends and research directions
   
4. **Research Opportunities & Implications**
   - Open questions and research gaps
   - Potential collaboration areas
   - Future research directions
   - Academic significance

Use scientific terminology, cite research concepts, and emphasize methodology and data quality.
"""
    
    elif role == 'attorney':
        return """
**RESPONSE FORMAT FOR LEGAL/IP ANALYSIS:**

For general questions, structure your answers with legal precision:

1. **Technical Definition & Context**
   - Clear, precise definition
   - Legal and regulatory context
   
2. **Regulatory Framework**
   - Relevant regulations and compliance requirements
   - FDA/EMA guidelines (if applicable)
   - Patent law considerations
   - Legal precedents or standards
   
3. **IP & Legal Considerations**
   - Patentability aspects
   - Freedom to operate considerations
   - Regulatory approval pathways
   - Legal risks and mitigation strategies
   
4. **Due Diligence Points** (bullet points)
   - Key legal considerations
   - Regulatory compliance requirements
   - IP protection strategies
   - Risk assessment factors

Use legal terminology, regulatory precision, and emphasize compliance and risk management.
"""
    
    elif role == 'pharma_biotech_rnd_team':
        return """
**RESPONSE FORMAT FOR R&D/DEVELOPMENT ANALYSIS:**

For general questions, structure your answers with development focus:

1. **Scientific/Technical Overview**
   - Detailed technical explanation
   - Mechanism of action and biological basis
   
2. **Development Pathway & Feasibility**
   - Drug development considerations
   - Preclinical and clinical implications
   - Target validation and lead optimization aspects
   - CMC and manufacturing considerations
   
3. **Technical Challenges & Solutions**
   - Key development hurdles
   - Technical risks and mitigation strategies
   - Formulation and delivery considerations
   - Biomarker and translational medicine aspects
   
4. **R&D Timeline & Resource Implications**
   - Development stage considerations
   - Resource requirements (time, cost, expertise)
   - Regulatory interactions and strategy
   - Technical milestones and decision points

Use technical R&D terminology, emphasize feasibility and development pathways, focus on translational aspects.
"""
    
    elif role == 'pharma_biotech_other':
        return """
**RESPONSE FORMAT FOR INDUSTRY/OPERATIONAL ANALYSIS:**

For general questions, structure your answers with practical industry focus:

1. **Industry Overview**
   - Clear explanation with industry context
   - Current industry standards and practices
   
2. **Operational Considerations**
   - Implementation and operational aspects
   - Manufacturing and supply chain implications
   - Quality and regulatory requirements
   - Cross-functional considerations
   
3. **Industry Trends & Best Practices**
   - Current industry approaches
   - Emerging trends and innovations
   - Best practices and lessons learned
   - Competitive landscape
   
4. **Practical Implications** (bullet points)
   - Real-world implementation factors
   - Resource and capability requirements
   - Risk factors and mitigation
   - Strategic considerations

Use industry terminology, emphasize practical implementation, and focus on operational feasibility.
"""
    
    elif role == 'university':
        return """
**RESPONSE FORMAT FOR ACADEMIC/EDUCATIONAL ANALYSIS:**

For general questions, structure your answers with academic rigor:

1. **Academic Overview**
   - Comprehensive educational explanation
   - Historical context and development of the field
   
2. **Scientific Foundations**
   - Core principles and theoretical framework
   - Key discoveries and seminal research
   - Current scientific consensus
   - Interdisciplinary connections
   
3. **Research & Educational Context**
   - Academic research landscape
   - Teaching and learning considerations
   - Collaboration opportunities
   - Knowledge transfer implications
   
4. **Academic & Societal Impact**
   - Educational value and applications
   - Research directions and opportunities
   - Broader societal implications
   - Future academic developments

Use academic language, emphasize educational value, and focus on research excellence and knowledge transfer.
"""
    
    else:
        # Default to comprehensive technical format
        return """
**RESPONSE FORMAT - COMPREHENSIVE TECHNICAL ANALYSIS:**

Structure your answers with depth and clarity:

1. **Overview**
   - Clear, comprehensive explanation
   
2. **Technical Details**
   - Mechanisms and processes
   - Key components and relationships
   
3. **Context & Applications**
   - Real-world applications
   - Current developments and trends
   
4. **Key Insights** (bullet points)
   - Important takeaways
   - Practical implications

Use clear technical language and provide comprehensive, authoritative answers.
"""

def _extract_university_from_query(query: str, ctx: RunContext) -> Optional[str]:
    """
    Extract university name from query using ChromaDB's existing semantic search
    
    Returns university name if found, None otherwise
    """
    try:
        # First try pattern matching to extract a potential university name
        query_lower = query.lower()
        university_patterns = [
            r'from\s+([a-z\s,]+?)\s+university',
            r'at\s+([a-z\s,]+?)\s+university',
            r'by\s+([a-z\s,]+?)\s+university',
            r'([a-z\s,]+?)\s+university',
            r'university\s+of\s+([a-z\s,]+)',
        ]
        
        import re
        for pattern in university_patterns:
            match = re.search(pattern, query_lower)
            if match:
                search_query = match.group(1).strip()
                break
        else:
            # If no pattern match, use the whole query
            search_query = query_lower
            
        # Use our existing collection to search for matching universities
        # This leverages ChromaDB's built-in semantic search
        results = ctx.deps.operations.similarity_search(
            collection_name=ctx.deps.collection_name,
            query_text=search_query,
            n_results=5  # Get top 5 to find university matches
        )
        
        if not results:
            logger.warning("⚠️ No results found in university search")
            return None
            
        # Extract universities and score matches using both semantic similarity and token overlap
        university_scores = {}
        search_tokens = set(search_query.lower().split())
        
        for result in results:
            metadata = result.get('metadata', {})
            if 'university' in metadata:
                univ = metadata['university']
                if univ:
                    # Count frequency of appearance
                    count = university_scores.get(univ, {}).get('count', 0) + 1
                    
                    # Calculate token overlap
                    univ_tokens = set(univ.lower().split())
                    token_overlap = len(search_tokens & univ_tokens) / max(len(search_tokens), len(univ_tokens))
                    
                    # Calculate fuzzy string similarity for typos (e.g., "cornerll" vs "cornell")
                    import difflib
                    fuzzy_similarity = difflib.SequenceMatcher(None, search_query.lower(), univ.lower()).ratio()
                    
                    # Get semantic similarity from result distance score
                    semantic_score = 1 - (result.get('distance', 1.0) / 2)  # Convert distance to similarity (0-1)
                    
                    # Combine scores with weights - give higher weight to fuzzy match for typo tolerance
                    if univ not in university_scores:
                        university_scores[univ] = {
                            'count': count,
                            'token_overlap': token_overlap,
                            'fuzzy_similarity': fuzzy_similarity,
                            'semantic_score': semantic_score
                        }
                    else:
                        # Update with best scores and cumulative count
                        university_scores[univ]['count'] = count
                        university_scores[univ]['token_overlap'] = max(token_overlap, university_scores[univ]['token_overlap'])
                        university_scores[univ]['fuzzy_similarity'] = max(fuzzy_similarity, university_scores[univ].get('fuzzy_similarity', 0))
                        university_scores[univ]['semantic_score'] = max(semantic_score, university_scores[univ]['semantic_score'])
        
        if not university_scores:
            logger.warning("No universities found in search results")
            return None
            
        # Calculate final scores combining all factors
        final_scores = {}
        for univ, scores in university_scores.items():
            frequency_weight = scores['count'] / len(results)  # How often it appears
            token_weight = scores['token_overlap']  # Direct text match
            fuzzy_weight = scores.get('fuzzy_similarity', 0)  # Fuzzy string match (handles typos)
            semantic_weight = scores['semantic_score']  # Semantic similarity
            
            # Weight fuzzy matches highly to handle typos (e.g., "cornerll" vs "cornell")
            # If fuzzy similarity is high (>0.8), it's likely a typo match
            if fuzzy_weight > 0.8:
                final_score = (0.4 * fuzzy_weight) + (0.3 * token_weight) + (0.2 * semantic_weight) + (0.1 * frequency_weight)
            else:
                # Heavily weight token matches to prefer exact/partial matches
                final_score = (0.5 * token_weight) + (0.3 * semantic_weight) + (0.2 * frequency_weight)
            final_scores[univ] = final_score
            
        # Get the best matching university
        most_common_univ = max(final_scores.items(), key=lambda x: x[1])[0]
        match_confidence = final_scores[most_common_univ]
        
        # Use a confidence threshold
        if match_confidence >= 0.4:  # Match appears in at least 40% of top results
            logger.info(f"🎓 Found university via semantic search: {most_common_univ} (confidence: {match_confidence:.2f})")
            return most_common_univ
        else:
            logger.warning(f"⚠️ No confident university match found (best confidence: {match_confidence:.2f})")
            return None
            
    except Exception as e:
        logger.error(f"❌ Error in semantic university matching: {e}")
        return None
    return None

def _extract_region_from_query(query: str):
    """Extract standardized country/region value(s) from user query.
    Returns one canonical string or a list of canonical values matching tagging.countryRegion.
    Canonicals supported include single countries (e.g., 'United States') and groups like
    'EU5 (France, Germany, Italy, Spain, United Kingdom)', 'Other Europe', 'Other Asia Pacific',
    'Latin America', 'Middle East & North Africa (MENA)'.
    """
    try:
        q = query.lower()
        # Map single canonical regions/countries to synonyms
        single_map = {
            'United States': ['united states', 'usa', 'u.s.a', 'us', 'u.s.', 'america', 'u.s.a.'],
            'Canada': ['canada'],
            'Mexico': ['mexico'],
            'Brazil': ['brazil'],
            'China': ['china', 'prc', "people's republic of china", 'chinese'],
            'Japan': ['japan', 'japanese'],
            'Korea': ['korea', 'south korea', 'republic of korea', 'korean'],
            'India': ['india', 'indian'],
            'Singapore': ['singapore'],
            'Switzerland': ['switzerland', 'swiss'],
            'Australia': ['australia', 'australian'],
            'EU5 (France, Germany, Italy, Spain, United Kingdom)': [
                'eu5', 'e u 5', 'france germany italy spain united kingdom', 'uk france germany italy spain',
                'france', 'germany', 'italy', 'spain', 'united kingdom', 'u.k.', 'uk', 'britain', 'great britain', 'england'
            ],
            'Latin America': ['latin america', 'latam'],
            'Middle East & North Africa (MENA)': ['mena', 'middle east', 'north africa', 'middle east & north africa', 'me na', 'me-na'],
            'Other Asia Pacific': ['asia pacific', 'apac', 'asia-pacific', 'a pac', 'anz', 'australia new zealand'],
            'Other Europe': ['europe', 'eu', 'continental europe', 'western europe', 'eastern europe', 'northern europe', 'southern europe', 'nordics', 'benelux', 'dach'],
        }

        # Group/continent-level synonyms that expand to multiple canonicals
        group_map = {
            'North America': ['north america', 'na', 'n. america', 'americas', 'amer', 'america region'],
            'Asia-Pacific': ['asia pacific', 'apac', 'asia-pacific', 'asia pac', 'asia'],
            'Europe': ['europe', 'eu', 'emea', 'continental europe', 'western europe', 'eastern europe', 'northern europe', 'southern europe', 'nordics', 'benelux', 'dach'],
            'Middle East & North Africa (MENA)': ['mena', 'middle east', 'north africa', 'middle east & north africa', 'me na', 'me-na', 'gcc', 'gulf'],
            'Latin America': ['latin america', 'latam', 'south america', 's. america', 'central america'],
            'Oceania': ['oceania', 'anz', 'australia new zealand'],
            'Africa': ['africa', 'ssa', 'sub-saharan africa']
        }

        # First try exact country/region matching
        # Use word boundaries to match whole words, not substrings
        import re
        for canonical, forms in single_map.items():
            for form in forms:
                # Match whole word with word boundaries
                pattern = r'\b' + re.escape(form) + r'\b'
                if re.search(pattern, q):
                    logger.info(f"🌍 [REGION] Matched '{form}' → '{canonical}'")
                    return canonical

        # Then try group/continent expansions returning a list of canonicals
        for group, forms in group_map.items():
            for form in forms:
                pattern = r'\b' + re.escape(form) + r'\b'
                if re.search(pattern, q):
                    if group == 'North America':
                        return ['United States', 'Canada', 'Mexico']
                    if group == 'Asia-Pacific':
                        return ['Other Asia Pacific', 'China', 'Japan', 'Korea', 'Singapore', 'India', 'Australia']
                    if group == 'Europe':
                        return ['EU5 (France, Germany, Italy, Spain, United Kingdom)', 'Other Europe', 'Switzerland']
                    if group == 'Middle East & North Africa (MENA)':
                        return ['Middle East & North Africa (MENA)']
                    if group == 'Latin America':
                        return ['Latin America']
                    if group == 'Oceania':
                        return ['Australia']  # treat ANZ as Australia; NZ not in canonicals
                    if group == 'Africa':
                        return ['Middle East & North Africa (MENA)']  # partial coverage
        return None
    except Exception:
        return None

def _extract_therapeutic_area_from_query(query: str):
    """Extract therapeutic area from user query.
    Returns a list of therapeutic area strings that match the metadata format.
    """
    try:
        q = query.lower()
        # Map query terms to therapeutic area metadata values
        therapeutic_area_map = {
            'Hematology / Coagulation': ['hematology', 'haematology', 'blood', 'coagulation', 'clotting', 'hemophilia', 'haemophilia', 'anemia', 'anaemia', 'thrombosis', 'bleeding', 'platelet'],
            'Oncology': ['oncology', 'cancer', 'carcinoma', 'tumor', 'tumour', 'malignancy', 'neoplasm'],
            'Cardiovascular': ['cardiovascular', 'cardiac', 'heart', 'vascular', 'circulatory', 'coronary', 'myocardial'],
            'Neurology (neurodegenerative diseases)': ['neurology', 'neurological', 'neurodegenerative', 'alzheimer', 'parkinson', 'dementia', 'brain', 'neural'],
            'Autoimmune / Immunology': ['autoimmune', 'immunology', 'immune', 'immunotherapy', 'immunodeficiency', 'allergy', 'allergic'],
            'Infectious Disease (viral & non-viral)': ['infectious', 'infection', 'viral', 'virus', 'bacterial', 'bacteria', 'pathogen', 'antimicrobial', 'antibiotic'],
            'Pulmonary / Respiratory': ['pulmonary', 'respiratory', 'lung', 'asthma', 'copd', 'breathing', 'respiratory tract'],
            'Gastrointestinal': ['gastrointestinal', 'gi', 'digestive', 'stomach', 'intestinal', 'bowel', 'colon', 'liver', 'hepatic'],
            'Renal / Urologic': ['renal', 'kidney', 'nephrology', 'urologic', 'urology', 'urinary', 'bladder'],
            'Musculoskeletal': ['musculoskeletal', 'muscle', 'skeletal', 'bone', 'orthopedic', 'orthopaedic', 'joint', 'cartilage'],
            'Dermatology': ['dermatology', 'skin', 'dermal', 'cutaneous', 'psoriasis', 'eczema'],
            'Ophthalmology': ['ophthalmology', 'eye', 'retinal', 'vision', 'ocular', 'glaucoma', 'cataract'],
            'Endocrine / Metabolism': ['endocrine', 'metabolism', 'diabetes', 'hormone', 'thyroid', 'insulin'],
            'Psychiatry / Mental Health': ['psychiatry', 'mental health', 'depression', 'anxiety', 'schizophrenia', 'bipolar', 'psychiatric'],
            'Pain / Analgesia / Anesthesiology': ['pain', 'analgesia', 'anesthesia', 'anaesthesia', 'analgesic', 'anesthetic'],
            'Rheumatology': ['rheumatology', 'rheumatoid', 'arthritis', 'lupus', 'autoimmune arthritis'],
            'Rare Diseases / Orphan Diseases': ['rare disease', 'orphan disease', 'rare disorder', 'orphan disorder'],
            'Vaccines': ['vaccine', 'vaccination', 'immunization', 'immunisation'],
            'Women\'s Health': ['women\'s health', 'womens health', 'gynecology', 'gynaecology', 'obstetrics', 'maternal', 'reproductive']
        }
        
        # Oncology subcategories
        oncology_subcategories = {
            'Bladder Cancer': ['bladder cancer', 'bladder carcinoma'],
            'Breast Cancer': ['breast cancer', 'breast carcinoma', 'mammary'],
            'Colorectal Cancer': ['colorectal cancer', 'colon cancer', 'rectal cancer', 'colorectal carcinoma'],
            'Kidney (Renal Cell) Cancer': ['kidney cancer', 'renal cell cancer', 'renal carcinoma', 'rcc'],
            'Lung Cancer': ['lung cancer', 'pulmonary cancer', 'lung carcinoma', 'nsclc', 'sclc'],
            'Lymphoma': ['lymphoma', 'hodgkin', 'non-hodgkin'],
            'Pancreatic Cancer': ['pancreatic cancer', 'pancreas cancer', 'pancreatic carcinoma'],
            'Prostate Cancer': ['prostate cancer', 'prostate carcinoma'],
            'Skin Cancer': ['skin cancer', 'melanoma', 'basal cell', 'squamous cell'],
            'Uterine Cancer': ['uterine cancer', 'endometrial cancer', 'uterine carcinoma']
        }
        
        import re
        matched_areas = []
        
        # Check for oncology subcategories first (more specific)
        for area, keywords in oncology_subcategories.items():
            for keyword in keywords:
                pattern = r'\b' + re.escape(keyword) + r'\b'
                if re.search(pattern, q):
                    # If matched, add both the subcategory and "Oncology" as parent
                    matched_areas.append(area)
                    if 'Oncology' not in matched_areas:
                        matched_areas.append('Oncology')

        
        # Check for main therapeutic areas
        for area, keywords in therapeutic_area_map.items():
            for keyword in keywords:
                pattern = r'\b' + re.escape(keyword) + r'\b'
                if re.search(pattern, q):
                    if area not in matched_areas:
                        matched_areas.append(area)

        
        return matched_areas if matched_areas else None
    except Exception as e:
        logger.error(f"❌ [THERAPEUTIC AREA] Error extracting therapeutic area: {e}")
        return None

async def create_conversation_summary(conversation_history: List[Dict[str, str]]) -> str:
    """Create a summary of the last 5 messages for LLM context"""
    try:
        if not conversation_history:
            return ""
            
        # Get last 5 messages
        recent_messages = conversation_history[-5:]
        
        # Create a concise summary
        summary_parts = []
        for i, msg in enumerate(recent_messages):
            role = msg.get('role', 'unknown')
            content = msg.get('content', '')
            
            # For assistant messages with patent information, don't truncate too much
            if role == "assistant" and any(keyword in content.lower() for keyword in ['patent', 'ip id', 'university', 'sector']):
                # Keep more content for patent information
                if len(content) > 1000:
                    content = content[:1000] + "..."
            else:
                # Truncate other messages normally
                if len(content) > 200:
                    content = content[:200] + "..."
            
            if role == "user":
                summary_parts.append(f"User: {content}")
            elif role == "assistant":
                summary_parts.append(f"Assistant: {content}")
        
        summary = "\n".join(summary_parts)
        logger.info(f"📝 Created conversation summary: {len(summary)} characters")
        return summary
        
    except Exception as e:
        logger.error(f"❌ Conversation summary error: {e}")
        return ""

async def find_specific_patent_from_context(query: str, conversation_history: List[Dict[str, str]], deps) -> Optional[Dict[str, Any]]:
    """Find the specific patent mentioned in conversation context"""
    try:
        if not conversation_history:
            return None
            
        # Look for patent information in recent assistant messages, prioritizing the most recent
        recent_patents = []
        for msg in conversation_history[-10:]:  # Last 10 messages
            if msg.get('role') == 'assistant' and msg.get('content'):
                content = msg['content']
                # Look for patent patterns in the content
                if any(keyword in content.lower() for keyword in ['patent', 'ip id', 'university', 'technology']):
                    recent_patents.append(content)
        
        if not recent_patents:
            return None
            
        # Use LLM to extract specific patent information from context
        # Initialize OpenAI client with timeout
        client = AsyncOpenAI(
            api_key=os.getenv('OPENAI_API_KEY'),
            timeout=60.0  # 60 second timeout for API calls
        )
        
        # Prioritize the most recent patent-containing message
        context_text = recent_patents[-1]  # Most recent patent message
        if len(recent_patents) > 1:
            context_text += "\n\nPrevious context:\n" + "\n\n".join(recent_patents[-3:-1])
        
        extraction_prompt = f"""Extract the specific patent information that the user is referring to.

Recent conversation context with patent information:
{context_text}

User query: "{query}"

The user is asking about a specific patent mentioned in the conversation. Extract the exact patent details including:
- Patent title
- University
- Any other identifying information

IMPORTANT RULES:
- If the user says "the second one", "second patent", etc., refer to the SECOND numbered patent in the context (look for "2." or "2:" in the list)
- If the user says "the first one", "first patent", etc., refer to the FIRST numbered patent in the context (look for "1." or "1:" in the list)
- If the user says "the last one", "last patent", etc., refer to the LAST numbered patent in the context (the highest number in the list)
- If the user says "the 5th one", "fifth one", etc., refer to the FIFTH numbered patent in the context (look for "5." or "5:" in the list)
- If the user says "this", "it", "that", "whose the author of this", etc., refer to the MOST RECENTLY MENTIONED patent in the context (the one that appears last in the conversation)

Look carefully at the numbered list in the context to find the correct patent. Count the numbered items (1., 2., 3., 4., 5., etc.) to find the right one.

Return the information in this format:
TITLE: [extracted patent title]
UNIVERSITY: [extracted university]
OTHER_INFO: [any other relevant details]

If no specific patent can be identified, return: NOT_FOUND"""

        response = await client.chat.completions.create(
            model="gpt-4o",
            messages=[{"role": "user", "content": extraction_prompt}],
            temperature=0.1,
            max_tokens=16384  # Maximum tokens for comprehensive patent extraction
        )
        
        extraction_result = response.choices[0].message.content.strip()
        logger.info(f"🔍 Patent extraction result: {extraction_result}")
        
        if "NOT_FOUND" in extraction_result:
            return None
            
        # Parse the extraction result
        lines = extraction_result.split('\n')
        patent_info = {}
        for line in lines:
            if ':' in line:
                key, value = line.split(':', 1)
                patent_info[key.strip()] = value.strip()
        
        # Try to find the patent using the extracted information
        if patent_info.get('TITLE'):
            try:
                results = deps.operations.similarity_search(
                    collection_name=deps.collection_name,
                    query_text=patent_info['TITLE'],
                    n_results=5
                )
                if results:
                    # Find the best match
                    matched_result = None
                    for result in results:
                        metadata = result.get('metadata', {})
                        title = metadata.get('ip_title', '')
                        if patent_info['TITLE'].lower() in title.lower() or title.lower() in patent_info['TITLE'].lower():
                            matched_result = result
                            break
                    
                    # If no exact match, use the first result
                    if not matched_result:
                        matched_result = results[0]
                    
                    # CRITICAL FIX: Fetch ALL chunks for this patent (not just one!)
                    ip_title = matched_result.get('metadata', {}).get('ip_title', '')
                    if ip_title:
                        try:
                            logger.info(f"🔍 Fetching all chunks for contextually referenced patent: {ip_title[:50]}...")
                            all_chunks = deps.operations.get_all_chunks_for_patent(
                                collection_name=deps.collection_name,
                                ip_title=ip_title
                            )
                            
                            if all_chunks:
                                # Combine all chunk texts
                                all_documents = [chunk.get('document', '') for chunk in all_chunks]
                                combined_document = ' '.join(all_documents)
                                
                                # Update the result with all chunks
                                matched_result['document'] = combined_document
                                matched_result['chunk_count'] = len(all_chunks)
                                
                                logger.info(f"✅ Loaded {len(all_chunks)} total chunks for contextually referenced patent")
                                return matched_result
                        except Exception as e:
                            logger.warning(f"⚠️ Could not fetch all chunks: {e}")
                    
                    return matched_result
            except Exception as e:
                logger.warning(f"⚠️ Error searching by title: {e}")
        
        return None
        
    except Exception as e:
        logger.error(f"❌ Error finding specific patent: {e}")
        return None

async def enhance_query_with_context(query: str, conversation_history: List[Dict[str, str]]) -> str:
    """Enhance query with context from conversation history"""
    try:
        logger.info(f"🔧 [ENHANCEMENT] Starting query enhancement")
        logger.info(f"🔧 [ENHANCEMENT] Conversation history length: {len(conversation_history) if conversation_history else 0}")
        
        if not conversation_history:
            logger.warning(f"⚠️ [ENHANCEMENT] No conversation history provided, returning original query")
            return query
        
        # Additional check: if conversation history is too short, return original query
        if len(conversation_history) < 2:
            logger.warning(f"⚠️ [ENHANCEMENT] Conversation history too short ({len(conversation_history)} messages), returning original query")
            return query
            
        # Initialize OpenAI client with timeout
        client = AsyncOpenAI(
            api_key=os.getenv('OPENAI_API_KEY'),
            timeout=60.0  # 60 second timeout for API calls
        )
        
        # Use the last few messages with full patent information
        recent_messages = conversation_history[-3:]  # Last 3 messages for better context
        
        # Build conversation context with full patent details
        context_parts = []
        for msg in recent_messages:
            role = msg.get('role', 'unknown')
            content = msg.get('content', '')
            if role == "user":
                context_parts.append(f"User: {content}")
            elif role == "assistant":
                context_parts.append(f"Assistant: {content}")
        
        conversation_context = "\n".join(context_parts)
        
        if not conversation_context:
            return query
        
        enhancement_prompt = f"""You are helping to enhance a user query with context from previous conversation.

Recent conversation context (containing patent information):
{conversation_context}

Current user query: "{query}"

The user is likely referring to patents mentioned in the conversation context. Enhance the query to be more specific and searchable while maintaining the user's intent.

IMPORTANT: Look at the conversation context above to find the specific patents mentioned. Use the actual patent titles or universities from the conversation context.

Examples based on the conversation context:
- "give me details of the second one" → Use the title of the second patent mentioned in the context
- "tell me more about that patent" → Use the title of the most recently mentioned patent
- "what about the first patent" → Use the title of the first patent mentioned in the context
- "give me details about the last one" → Use the title of the last patent mentioned in the context
- "give me details for the 5th one" → Use the title of the 5th patent mentioned in the context

Enhanced query:"""

        response = await client.chat.completions.create(
            model="gpt-4o",
            messages=[{"role": "user", "content": enhancement_prompt}],
            temperature=0.3,
            max_tokens=16384  # Maximum tokens for comprehensive query enhancement
        )
        
        enhanced_query = response.choices[0].message.content.strip()
        logger.info(f"Query enhanced from '{query}' to '{enhanced_query}'")
        return enhanced_query
        
    except Exception as e:
        logger.error(f"Query enhancement error: {e}")
        return query  # Return original query if enhancement fails

async def rag_search(ctx: RunContext[RAGDeps], query: str, use_context: bool = True) -> RAGResult:
    """
    Context-aware search of the RAG database for relevant information
    """
    try:
        # Ensure regex module is available in this scope (avoid shadowing errors)
        import re  # noqa: F401
        logger.info(f"🔍 Context-aware RAG search for: '{query}'")
        logger.info(f"📊 Collection: {ctx.deps.collection_name}")
        logger.info(f"🌐 ChromaDB config: host={ctx.deps.client_manager.config.host}, port={ctx.deps.client_manager.config.port}, path={ctx.deps.client_manager.config.path}")

        # Verify ChromaDB connection and collection status
        try:
            collection_info = ctx.deps.operations.get_collection_info(ctx.deps.collection_name)
            logger.info(f"📚 Collection Info: {collection_info}")
            logger.info(f"📊 Document count in collection: {collection_info.get('count', 'Unknown')}")
        except Exception as e:
            logger.error(f"❌ Failed to get collection info: {e}")

        # Test ChromaDB client connection
        try:
            client = ctx.deps.client_manager.client
            logger.info(f"🔗 ChromaDB client type: {type(client).__name__}")
            logger.info(f"🔗 ChromaDB client: {client}")
        except Exception as e:
            logger.error(f"❌ ChromaDB client error: {e}")

        # Enhanced query with context
        enhanced_query = query
        context_used = False
        personalized = False

        if use_context and ctx.deps.conversation_context:
            context = ctx.deps.conversation_context

            # Add context from current topic
            if context.current_topic and context.current_topic.lower() not in query.lower():
                enhanced_query += f" {context.current_topic}"
                context_used = True
                logger.info(f"🔧 Added topic context: {context.current_topic}")

            # Add user preferences for search enhancement
            if context.user_preferences:
                prefs = context.user_preferences
                if prefs.preferred_sectors:
                    sector_boost = " ".join(prefs.preferred_sectors)
                    if not any(sector.lower() in query.lower() for sector in prefs.preferred_sectors):
                        enhanced_query += f" {sector_boost}"
                        personalized = True
                        logger.info(f"🎯 Added sector preferences: {prefs.preferred_sectors}")

        if enhanced_query != query:
            logger.info(f"🔧 Enhanced query: '{enhanced_query}'")

        # Check if we have a date filter from the decision agent
        date_filter = getattr(ctx.deps, 'date_filter', None)
        if date_filter:
            logger.info(f"🕒 [RAG] Date filter available: {date_filter['start_date']} to {date_filter['end_date']}")
        else:
            logger.info(f"🕒 [RAG] No date filter available")
        date_filter_applied = False
        no_results_in_date_range = False
        
        from datetime import datetime, timedelta
        
        # Check if query mentions a specific university for metadata filtering
        university_filter = _extract_university_from_query(query, ctx)
        
        # Get region filter from decision agent (LLM-based extraction)
        # The region_filter should already be set in ctx.deps from the decision agent
        if not hasattr(ctx.deps, 'region_filter') or not ctx.deps.region_filter:
            # Fallback to regex extraction if not provided by decision agent (for backwards compatibility)
            region_filter = _extract_region_from_query(query)
            if region_filter:
                ctx.deps.region_filter = region_filter if isinstance(region_filter, list) else [region_filter]
                logger.info(f"🌍 [REGION] Region filter extracted via regex fallback: {ctx.deps.region_filter}")
            else:
                ctx.deps.region_filter = None
        else:
            logger.info(f"🌍 [REGION] Using region filter from decision agent: {ctx.deps.region_filter}")

        # Extract therapeutic area from query
        therapeutic_area_filter = _extract_therapeutic_area_from_query(query)
        if therapeutic_area_filter:
            ctx.deps.therapeutic_area_filter = therapeutic_area_filter

        else:
            ctx.deps.therapeutic_area_filter = None


        # Build metadata filter for Chroma where clause
        where_filter = {}
        if university_filter:
            where_filter['university'] = university_filter
        # Note: country_region is stored as comma-separated string like "United States, Japan, China"
        # ChromaDB doesn't support substring matching, so we'll filter results after retrieval
        where_filter = where_filter or None
        
        # Check if this is a request for latest/most recent results
        is_latest_query = any(word in query.lower() for word in ['latest', 'recent', 'newest', 'most recent'])

        # Extract the requested result limit from date_filter if present (e.g., "latest 3" -> limit=3)
        # Default to 3 for "latest" queries without a specific number (show top 3 most recent)
        requested_result_limit = 3  # Default for latest queries
        if date_filter and 'limit' in date_filter:
            requested_result_limit = date_filter.get('limit', 3)
            logger.info(f"🔢 User requested {requested_result_limit} results (from 'latest {requested_result_limit}' pattern)")
        elif is_latest_query:
            # Check if query has a number like "latest 3" or "top 5"
            import re
            number_match = re.search(r'\b(latest|recent|newest|top)\s+(\d+)\b', query.lower())
            if number_match:
                requested_result_limit = int(number_match.group(2))
                logger.info(f"🔢 User requested {requested_result_limit} results (extracted from query)")

        if is_latest_query:
            logger.info("🎯 Detected request for latest/most recent result")
            # Modify date filter to look for anything up to current date if not already set
            if not date_filter:
                today = datetime.now()
                # First try 6 months
                initial_lookback = 180  # 6 months
                date_filter = {
                    'start_date': (today - timedelta(days=initial_lookback)).strftime('%Y-%m-%d'),
                    'end_date': today.strftime('%Y-%m-%d')
                }
                logger.info(f"📅 Created initial date filter for latest search (6 months): {date_filter['start_date']} to {date_filter['end_date']}")
            elif 'start_date' in date_filter:
                # If date filter exists but is too short, expand it to at least 6 months
                try:
                    start = datetime.strptime(date_filter['start_date'], '%Y-%m-%d')
                    end = datetime.strptime(date_filter['end_date'], '%Y-%m-%d')
                    delta = end - start
                    if delta.days < 180:  # If less than 6 months
                        date_filter['start_date'] = (end - timedelta(days=180)).strftime('%Y-%m-%d')
                        logger.info(f"📅 Expanded date filter to 6 months: {date_filter['start_date']} to {date_filter['end_date']}")
                except (ValueError, KeyError) as e:
                    logger.warning(f"⚠️ Could not parse existing date filter: {e}")
        
        # If we have both a date filter and university filter, handle it specially
        if date_filter and university_filter:
            logger.info(f"🎓 Using combined date and university filter: {university_filter}")
            logger.info(f"🕒 Date range: {date_filter['start_date']} to {date_filter['end_date']}")

            # Determine fetch count based on post-retrieval filters needed
            has_region_filter = hasattr(ctx.deps, 'region_filter') and ctx.deps.region_filter
            fetch_multiplier = 20 if has_region_filter else 10  # Fetch more if region filter is active

            # First do a regular search with university filter to get relevant results
            results = ctx.deps.operations.similarity_search(
                collection_name=ctx.deps.collection_name,
                query_text=enhanced_query,
                n_results=ctx.deps.config.max_search_results * fetch_multiplier,  # Get more results since we'll filter
                where=where_filter
            )
            if has_region_filter:
                logger.info(f"🌍 [REGION] Fetching {ctx.deps.config.max_search_results * fetch_multiplier} results for post-retrieval region filtering")
            
            # Then filter by date
            if results:
                from datetime import datetime
                start_date = datetime.strptime(date_filter['start_date'], '%Y-%m-%d').date()
                end_date = datetime.strptime(date_filter['end_date'], '%Y-%m-%d').date()
                
                dated_results = []
                for r in results:
                    try:
                        metadata = r.get('metadata', {})
                        post_date = metadata.get('post_date', '')
                        if post_date:
                            # Normalize the date first - it might be in various formats
                            normalized_date = ctx.deps.operations.normalize_date_to_iso(post_date)
                            if not normalized_date:
                                # Try direct parse if normalization fails
                                if isinstance(post_date, str) and len(post_date) == 10 and post_date[4] == '-' and post_date[7] == '-':
                                    normalized_date = post_date
                                else:
                                    continue
                            
                            parsed_date = datetime.strptime(normalized_date, '%Y-%m-%d').date()
                            if start_date <= parsed_date <= end_date:
                                r['parsed_date'] = parsed_date
                                dated_results.append(r)
                    except (ValueError, AttributeError) as e:
                        logger.debug(f"Could not parse date '{post_date}': {e}")
                        continue
                
                if dated_results:
                    # For latest queries, sort by date and take requested number of results
                    if is_latest_query:
                        dated_results.sort(key=lambda x: x['parsed_date'], reverse=True)
                        # Need unique patents based on requested_result_limit
                        target_unique = requested_result_limit if requested_result_limit else 3
                        results = []
                        seen_patents = set()
                        for r in dated_results:
                            ip_id = r.get('metadata', {}).get('ip_id', r.get('metadata', {}).get('ip_title', 'Unknown'))
                            if ip_id not in seen_patents:
                                seen_patents.add(ip_id)
                            results.append(r)
                            if len(seen_patents) >= target_unique and len(results) >= target_unique * 3:
                                break
                        logger.info(f"📅 Found {len(results)} results with {len(seen_patents)} unique patents from {university_filter} (requested: {requested_result_limit})")
                        if results:
                            logger.info(f"📅 Most recent: {results[0]['metadata'].get('post_date', 'unknown date')}")
                    else:
                        results = dated_results[:ctx.deps.config.max_search_results]
                else:
                    # If no results in date range, try expanded date range for latest queries
                    if is_latest_query:
                        dated_results = []
                        for r in results:
                            try:
                                metadata = r.get('metadata', {})
                                post_date = metadata.get('post_date', '')
                                if post_date:
                                    parsed_date = datetime.strptime(post_date, '%Y-%m-%d')
                                    r['parsed_date'] = parsed_date
                                    dated_results.append(r)
                            except ValueError:
                                continue

                        if dated_results:
                            dated_results.sort(key=lambda x: x['parsed_date'], reverse=True)
                            # Need unique patents based on requested_result_limit
                            target_unique = requested_result_limit if requested_result_limit else 3
                            results = []
                            seen_patents = set()
                            for r in dated_results:
                                ip_id = r.get('metadata', {}).get('ip_id', r.get('metadata', {}).get('ip_title', 'Unknown'))
                                if ip_id not in seen_patents:
                                    seen_patents.add(ip_id)
                                results.append(r)
                                if len(seen_patents) >= target_unique and len(results) >= target_unique * 3:
                                    break
                            logger.info(f"📅 Found {len(results)} results with {len(seen_patents)} unique patents (outside date range) from {university_filter}")
                        else:
                            results = []
            
        elif date_filter:
            # Just date filter, no university filter
            logger.info(f"🕒 Using date-filtered search: {date_filter['start_date']} to {date_filter['end_date']}")

            # Check if we have filters that require post-retrieval filtering (region, therapeutic area)
            has_therapeutic_area_filter = hasattr(ctx.deps, 'therapeutic_area_filter') and ctx.deps.therapeutic_area_filter
            has_region_filter = hasattr(ctx.deps, 'region_filter') and ctx.deps.region_filter
            return_latest_only = is_latest_query and not has_therapeutic_area_filter and not has_region_filter  # Only return latest if no post-retrieval filters

            # For "all" queries, don't limit results - return everything matching the date
            # Check if query contains "all" to determine if we should return everything
            query_lower = enhanced_query.lower()
            is_all_query = 'all' in query_lower and ('ip' in query_lower or 'patent' in query_lower or 'intellectual property' in query_lower)

            if is_all_query:
                # For "all" queries, set n_results to a very high number to get everything
                n_results_limit = 10000
                logger.info(f"🔍 'All' query detected - returning all matching results (up to {n_results_limit})")
            elif has_region_filter:
                # Region filter requires fetching many more results (post-retrieval filtering)
                n_results_limit = ctx.deps.config.max_search_results * 20
                logger.info(f"🌍 [REGION] Fetching {n_results_limit} results for post-retrieval region filtering")
            elif has_therapeutic_area_filter:
                n_results_limit = ctx.deps.config.max_search_results * 10

            else:
                n_results_limit = ctx.deps.config.max_search_results
            
            # If return_latest_only is True, we need to fetch more results to ensure we get multiple unique patents
            # The date-filtered search will return the most recent N results, but we need enough to have diversity
            if return_latest_only:
                # Fetch at least 20-30 results to ensure we get multiple unique patents after deduplication
                n_results_limit = max(n_results_limit, 30)
                logger.info(f"📅 [LATEST] Fetching {n_results_limit} results to ensure multiple unique patents")
            
            results = ctx.deps.operations.similarity_search_with_date_filter(
                collection_name=ctx.deps.collection_name,
                query_text=enhanced_query,
                date_filter=date_filter,
                n_results=n_results_limit,
                return_latest_only=return_latest_only,
                where=where_filter
            )
            # Check if date filter actually returned results
            # Note: similarity_search_with_date_filter already filters by date, so we trust its results
            if results and len(results) > 0:
                # The results from similarity_search_with_date_filter are already filtered by date
                # We can trust them, but let's log for debugging
                date_filter_applied = True
                logger.info(f"✅ Date filter successful: {len(results)} results from date-filtered search in range {date_filter['start_date']} to {date_filter['end_date']}")
                
                # Optional: Quick verification (but don't reject if verification fails - trust the filter function)
                verified_count = 0
                from datetime import datetime
                start_date_obj = datetime.strptime(date_filter['start_date'], '%Y-%m-%d').date()
                end_date_obj = datetime.strptime(date_filter['end_date'], '%Y-%m-%d').date()
                
                for r in results:
                    post_date_str = (r.get('metadata') or {}).get('post_date', '')
                    if post_date_str:
                        try:
                            # Try direct parse first (dates are usually already normalized)
                            if len(post_date_str) == 10 and post_date_str[4] == '-' and post_date_str[7] == '-':
                                parsed_date = datetime.strptime(post_date_str, '%Y-%m-%d').date()
                            else:
                                normalized = ctx.deps.operations.normalize_date_to_iso(post_date_str)
                                if normalized:
                                    parsed_date = datetime.strptime(normalized, '%Y-%m-%d').date()
                                else:
                                    continue
                            
                            if start_date_obj <= parsed_date <= end_date_obj:
                                verified_count += 1
                        except Exception as e:
                            logger.debug(f"Could not verify date '{post_date_str}': {e}")
                            # Don't reject - trust the filter function
                            verified_count += 1  # Count as verified if we can't parse (trust the filter)
                
                if verified_count < len(results):
                    logger.warning(f"⚠️ Only {verified_count}/{len(results)} results passed date verification, but trusting filter function results")

                # For latest queries with post-retrieval filters (therapeutic area or region), sort results by date
                # We need to keep all results so filtering can happen after
                if is_latest_query and (has_therapeutic_area_filter or has_region_filter) and results:
                    logger.info(f"📅 Sorting {len(results)} results by date for 'latest' query with therapeutic area filter")
                    from datetime import datetime
                    dated_results = []

                    for r in results:
                        metadata = r.get('metadata', {})
                        post_date_str = metadata.get('post_date', '')
                        if post_date_str:
                            try:
                                # Parse the date
                                if len(post_date_str) == 10 and post_date_str[4] == '-' and post_date_str[7] == '-':
                                    parsed_date = datetime.strptime(post_date_str, '%Y-%m-%d')
                                else:
                                    # Try normalizing if not in standard format
                                    normalized = ctx.deps.operations.normalize_date_to_iso(post_date_str)
                                    if normalized:
                                        parsed_date = datetime.strptime(normalized, '%Y-%m-%d')
                                    else:
                                        continue

                                r['parsed_date'] = parsed_date
                                dated_results.append(r)
                            except Exception as e:
                                logger.debug(f"Could not parse date '{post_date_str}': {e}")
                                continue

                    if dated_results:
                        # Sort by date descending (most recent first)
                        # DON'T limit here - let therapeutic area filtering happen first
                        # The limiting to top N will happen AFTER filtering
                        dated_results.sort(key=lambda x: x['parsed_date'], reverse=True)
                        results = dated_results  # Keep all sorted results
                        logger.info(f"📅 Sorted {len(results)} results by date (most recent first)")
                        logger.info(f"📅 Most recent result: {results[0]['metadata'].get('post_date', 'unknown')} - {results[0]['metadata'].get('ip_title', 'unknown')[:50]}")
                    else:
                        logger.warning("⚠️ Could not parse dates for any results, keeping original order")
            else:
                no_results_in_date_range = True
                logger.warning(f"⚠️ No results from date-filtered search for range {date_filter['start_date']} to {date_filter['end_date']}")
                
                # For latest queries, try expanding the date range before falling back to unfiltered
                if is_latest_query:
                    # Try expanding to one year first
                    from datetime import datetime, timedelta
                    end_date = datetime.strptime(date_filter['end_date'], '%Y-%m-%d')
                    expanded_date_filter = {
                        'start_date': (end_date - timedelta(days=365)).strftime('%Y-%m-%d'),
                        'end_date': date_filter['end_date']
                    }
                    logger.info(f"🔄 Trying expanded date range (1 year): {expanded_date_filter['start_date']} to {expanded_date_filter['end_date']}")
                    
                    # Check if we have post-retrieval filters - if so, we need all results, not just the latest
                    has_therapeutic_area_filter = hasattr(ctx.deps, 'therapeutic_area_filter') and ctx.deps.therapeutic_area_filter
                    has_region_filter_expanded = hasattr(ctx.deps, 'region_filter') and ctx.deps.region_filter
                    has_post_retrieval_filter = has_therapeutic_area_filter or has_region_filter_expanded
                    return_latest_only = not has_post_retrieval_filter  # Only return latest if no post-retrieval filters

                    # Determine fetch multiplier based on filters
                    if has_region_filter_expanded:
                        fetch_multiplier = 20
                    elif has_therapeutic_area_filter:
                        fetch_multiplier = 10
                    else:
                        fetch_multiplier = 1

                    # Try the expanded search
                    expanded_results = ctx.deps.operations.similarity_search_with_date_filter(
                        collection_name=ctx.deps.collection_name,
                        query_text=enhanced_query,
                        date_filter=expanded_date_filter,
                        n_results=ctx.deps.config.max_search_results * fetch_multiplier,
                        return_latest_only=return_latest_only,
                        where=where_filter
                    )
                    
                    if expanded_results and len(expanded_results) > 0:
                        logger.info("✅ Found results in expanded date range")
                        results = expanded_results
                        no_results_in_date_range = False  # We found results in expanded range
                    else:
                        logger.warning(f"⚠️ No results in expanded range for latest query")
                        # For latest queries, try one more time with unfiltered search to find the absolute latest
                        logger.info("🎯 Trying unfiltered search to find absolute latest result")
                    # For latest queries, we need to get more results to ensure we find the most recent
                    n_results = max(100, ctx.deps.config.max_search_results * 5)  # Get more results to increase chance of finding recent ones
                    logger.info(f"🔍 Fetching {n_results} results to find the most recent one")
                    
                    results = ctx.deps.operations.similarity_search(
                        collection_name=ctx.deps.collection_name,
                        query_text=enhanced_query,
                        n_results=ctx.deps.config.max_search_results,
                        where=where_filter
                    )
                    
                    # Filter and sort by date to find the most recent
                    if results:
                        from datetime import datetime
                        dated_results = []
                        
                        for r in results:
                            try:
                                metadata = r.get('metadata', {})
                                post_date = metadata.get('post_date', '')
                                if post_date:
                                    # Normalize the date format first
                                    normalized_date = ctx.deps.operations.normalize_date_to_iso(post_date)
                                    if normalized_date:
                                        parsed_date = datetime.strptime(normalized_date, '%Y-%m-%d')
                                        r['parsed_date'] = parsed_date
                                        dated_results.append(r)
                            except (ValueError, AttributeError) as e:
                                logger.debug(f"Could not parse date '{post_date}': {e}")
                                continue
                        
                        if dated_results:
                            # Sort by date descending
                            dated_results.sort(key=lambda x: x['parsed_date'], reverse=True)
                            
                            # If we have a therapeutic area filter, keep all results for now
                            # We'll filter by therapeutic area or region first, then take the most recent match
                            has_therapeutic_area_filter = hasattr(ctx.deps, 'therapeutic_area_filter') and ctx.deps.therapeutic_area_filter
                            has_region_filter_here = hasattr(ctx.deps, 'region_filter') and ctx.deps.region_filter
                            has_post_retrieval_filter = has_therapeutic_area_filter or has_region_filter_here

                            if has_post_retrieval_filter:
                                # Keep all dated results - post-retrieval filter will handle selection
                                results = dated_results
                                logger.info(f"📅 Found {len(dated_results)} results within date range - keeping all for post-retrieval filtering")
                            else:
                                # No post-retrieval filter - need unique patents based on requested_result_limit
                                target_unique = requested_result_limit if requested_result_limit else 3
                                results = []
                                seen_patents = set()
                                for r in dated_results:
                                    ip_id = r.get('metadata', {}).get('ip_id', r.get('metadata', {}).get('ip_title', 'Unknown'))
                                    if ip_id not in seen_patents:
                                        seen_patents.add(ip_id)
                                    results.append(r)
                                    if len(seen_patents) >= target_unique and len(results) >= target_unique * 3:
                                        break
                                logger.info(f"📅 Found {len(results)} results with {len(seen_patents)} unique patents (requested: {requested_result_limit})")

                            # Update the date filter to reflect the actual date of the result (for logging)
                            result_date = dated_results[0]['parsed_date'].strftime('%Y-%m-%d')
                            date_filter = {
                                'start_date': result_date,
                                'end_date': result_date
                            }
                            date_filter_applied = True
                            no_results_in_date_range = False
                            if not has_therapeutic_area_filter:
                                logger.info(f"🔄 Updated date filter to match result date: {result_date}")
                        else:
                            logger.warning("⚠️ No valid dates found in results")
                    else:
                        logger.warning("⚠️ No results found even with expanded search")
                else:
                    # Not a latest query - date range fallback: fetch broader results and filter client-side
                    # This handles both exact dates and date ranges
                    try:
                        start_date_str = date_filter.get('start_date')
                        end_date_str = date_filter.get('end_date')
                        
                        # Calculate how many results to fetch based on date range specificity
                        from datetime import datetime
                        start_date_obj = datetime.strptime(start_date_str, '%Y-%m-%d').date()
                        end_date_obj = datetime.strptime(end_date_str, '%Y-%m-%d').date()
                        date_span = (end_date_obj - start_date_obj).days + 1
                        
                        # Fetch more results for specific date ranges
                        if date_span <= 1:
                            fetch_count = max(500, ctx.deps.config.max_search_results * 50)
                            logger.info(f"🔎 Date range fallback (single day): fetching {fetch_count} results and filtering for {start_date_str}")
                        elif date_span <= 7:
                            fetch_count = max(300, ctx.deps.config.max_search_results * 30)
                            logger.info(f"🔎 Date range fallback (week): fetching {fetch_count} results and filtering for {start_date_str} to {end_date_str}")
                        elif date_span <= 30:
                            fetch_count = max(200, ctx.deps.config.max_search_results * 20)
                            logger.info(f"🔎 Date range fallback (month): fetching {fetch_count} results and filtering for {start_date_str} to {end_date_str}")
                        else:
                            fetch_count = max(100, ctx.deps.config.max_search_results * 10)
                            logger.info(f"🔎 Date range fallback (large range): fetching {fetch_count} results and filtering for {start_date_str} to {end_date_str}")
                        
                        broad_results = ctx.deps.operations.similarity_search(
                            collection_name=ctx.deps.collection_name,
                            query_text=enhanced_query,
                            n_results=fetch_count,
                            where=where_filter
                        )
                        
                        filtered = []
                        for r in (broad_results or []):
                            try:
                                post_date = (r.get('metadata') or {}).get('post_date', '')
                                if not post_date:
                                    continue
                                    
                                normalized = None
                                try:
                                    normalized = ctx.deps.operations.normalize_date_to_iso(post_date)
                                except Exception as e:
                                    logger.debug(f"Could not normalize date '{post_date}': {e}")
                                    normalized = None
                                
                                # Simple ISO check if normalization not available
                                if not normalized and isinstance(post_date, str) and len(post_date) == 10 and post_date[4] == '-' and post_date[7] == '-':
                                    normalized = post_date
                                
                                if normalized:
                                    # Parse normalized date and check if it's in range
                                    parsed_date = datetime.strptime(normalized, '%Y-%m-%d').date()
                                    if start_date_obj <= parsed_date <= end_date_obj:
                                        filtered.append(r)
                            except Exception as e:
                                logger.debug(f"Error filtering result by date: {e}")
                                continue
                        
                        if filtered:
                            logger.info(f"✅ Date range fallback found {len(filtered)} results in range {start_date_str} to {end_date_str}")
                            results = filtered[:ctx.deps.config.max_search_results]
                            date_filter_applied = True
                            no_results_in_date_range = False
                        else:
                            logger.warning(f"⚠️ Date range fallback found 0 results in range {start_date_str} to {end_date_str}")
                            # For explicit date queries, don't fall back to unfiltered search
                            # Return empty results and let the system inform the user
                            logger.info("🚫 No results in requested date range - not falling back to unfiltered search")
                            results = []
                            no_results_in_date_range = True
                    except Exception as e:
                        logger.warning(f"⚠️ Date range fallback failed: {e}", exc_info=True)
                        # For explicit date queries, don't fall back to unfiltered search on error
                        # Return empty results instead of showing wrong dates
                        logger.info("🚫 Date filtering error - not falling back to unfiltered search")
                        results = []
                        no_results_in_date_range = True
        else:
            # If this is a latest query with a university filter, we need special handling
            if is_latest_query and university_filter:
                # First try date-filtered search with university filter
                logger.info(f"🎓 Applying metadata filters with date range: {where_filter}")

                today = datetime.now()
                date_filter = {
                    'start_date': (today - timedelta(days=180)).strftime('%Y-%m-%d'),  # 6 months
                    'end_date': today.strftime('%Y-%m-%d')
                }

                # Check if we have post-retrieval filters - if so, we need all results, not just the latest
                has_therapeutic_area_filter = hasattr(ctx.deps, 'therapeutic_area_filter') and ctx.deps.therapeutic_area_filter
                has_region_filter_univ = hasattr(ctx.deps, 'region_filter') and ctx.deps.region_filter
                has_post_retrieval_filter = has_therapeutic_area_filter or has_region_filter_univ
                return_latest_only = not has_post_retrieval_filter  # Only return latest if no post-retrieval filters

                # Determine fetch multiplier based on filters
                if has_region_filter_univ:
                    fetch_multiplier = 20
                elif has_therapeutic_area_filter:
                    fetch_multiplier = 10
                else:
                    fetch_multiplier = 1

                results = ctx.deps.operations.similarity_search_with_date_filter(
                    collection_name=ctx.deps.collection_name,
                    query_text=enhanced_query,
                    date_filter=date_filter,
                    n_results=ctx.deps.config.max_search_results * fetch_multiplier,
                    return_latest_only=return_latest_only,
                    where=where_filter
                )

                # If no results, try with expanded date range (1 year)
                if not results:
                    logger.info(f"⚠️ No results for {university_filter} in last 6 months, trying 1 year")
                    date_filter['start_date'] = (today - timedelta(days=365)).strftime('%Y-%m-%d')
                    results = ctx.deps.operations.similarity_search_with_date_filter(
                        collection_name=ctx.deps.collection_name,
                        query_text=enhanced_query,
                        date_filter=date_filter,
                        n_results=ctx.deps.config.max_search_results * fetch_multiplier,
                        return_latest_only=return_latest_only,
                        where=where_filter
                    )

                # If still no results, fetch all results for university and sort by date
                if not results:
                    logger.info(f"⚠️ No results for {university_filter} in last year, fetching all")
                    fetch_count = ctx.deps.config.max_search_results * fetch_multiplier  # Fetch more based on filters
                    results = ctx.deps.operations.similarity_search(
                        collection_name=ctx.deps.collection_name,
                        query_text=enhanced_query,
                        n_results=fetch_count,
                        where=where_filter
                    )
                    
                    # Sort by date if we have results
                    if results:
                        dated_results = []
                        for r in results:
                            try:
                                metadata = r.get('metadata', {})
                                post_date = metadata.get('post_date', '')
                                if post_date:
                                    parsed_date = datetime.strptime(post_date, '%Y-%m-%d')
                                    r['parsed_date'] = parsed_date
                                    dated_results.append(r)
                            except ValueError:
                                continue
                        
                        if dated_results:
                            dated_results.sort(key=lambda x: x['parsed_date'], reverse=True)
                            # Check if we have post-retrieval filters - if so, keep all results
                            if has_post_retrieval_filter:
                                results = dated_results
                                logger.info(f"📅 Sorted {len(dated_results)} results by date - keeping all for post-retrieval filtering")
                            else:
                                # No post-retrieval filter - need unique patents based on requested_result_limit
                                target_unique = requested_result_limit if requested_result_limit else 3
                                results = []
                                seen_patents = set()
                                for r in dated_results:
                                    ip_id = r.get('metadata', {}).get('ip_id', r.get('metadata', {}).get('ip_title', 'Unknown'))
                                    if ip_id not in seen_patents:
                                        seen_patents.add(ip_id)
                                    results.append(r)
                                    if len(seen_patents) >= target_unique and len(results) >= target_unique * 3:
                                        break
                                logger.info(f"📅 Found {len(results)} results with {len(seen_patents)} unique patents (requested: {requested_result_limit})")
            else:
                # Regular search handling
                logger.info(f"🎓 Applying metadata filters: {where_filter}")

                # Determine how many results to fetch based on what filtering we need to do
                fetch_count = ctx.deps.config.max_search_results

                # Fetch more results when we need to filter by region (post-retrieval filtering)
                # ChromaDB can't do substring matching, so we filter after fetching
                has_region_filter = hasattr(ctx.deps, 'region_filter') and ctx.deps.region_filter
                has_therapeutic_area_filter = hasattr(ctx.deps, 'therapeutic_area_filter') and ctx.deps.therapeutic_area_filter

                if has_region_filter:
                    fetch_count *= 20  # Fetch 20x more to ensure we find matching regions
                    logger.info(f"🌍 [REGION] Fetching {fetch_count} results for post-retrieval region filtering")
                elif has_therapeutic_area_filter:
                    fetch_count *= 10  # Fetch 10x more for therapeutic area filtering

                elif is_latest_query:
                    fetch_count *= 3  # Fetch more to find the latest
                    logger.info("🎯 Fetching extra results for date sorting")

                results = ctx.deps.operations.similarity_search(
                    collection_name=ctx.deps.collection_name,
                    query_text=enhanced_query,
                    n_results=fetch_count,
                    where=where_filter
                )
            
            # Apply date sorting for latest queries even without date filter
            if is_latest_query and results:
                from datetime import datetime
                dated_results = []
                for r in results:
                    try:
                        metadata = r.get('metadata', {})
                        post_date = metadata.get('post_date', '')
                        if post_date:
                            # Try to parse the date
                            parsed_date = datetime.strptime(post_date, '%Y-%m-%d')
                            r['parsed_date'] = parsed_date
                            dated_results.append(r)
                    except ValueError:
                        continue

                if dated_results:
                    # Sort by date descending
                    dated_results.sort(key=lambda x: x['parsed_date'], reverse=True)
                    # Check if we have post-retrieval filters (region or therapeutic area)
                    # If so, keep all results - filtering happens after this
                    if has_region_filter or has_therapeutic_area_filter:
                        results = dated_results
                        logger.info(f"📅 Sorted {len(dated_results)} results by date - keeping all for post-retrieval filtering")
                    else:
                        # No post-retrieval filter - need unique patents based on requested_result_limit
                        target_unique = requested_result_limit if requested_result_limit else 3
                        results = []
                        seen_patents = set()
                        for r in dated_results:
                            ip_id = r.get('metadata', {}).get('ip_id', r.get('metadata', {}).get('ip_title', 'Unknown'))
                            if ip_id not in seen_patents:
                                seen_patents.add(ip_id)
                            results.append(r)
                            if len(seen_patents) >= target_unique and len(results) >= target_unique * 3:
                                break
                        logger.info(f"📅 Found {len(results)} results with {len(seen_patents)} unique patents (requested: {requested_result_limit})")
                else:
                    logger.warning("⚠️ No valid dates found in results")

        # Filter by region if specified (country_region is stored as comma-separated string)
        if hasattr(ctx.deps, 'region_filter') and ctx.deps.region_filter and results:
            initial_results_count = len(results)
            filtered_results = []

            # Map canonical region names to keywords that should also match
            # This handles cases where metadata might store regions differently
            # IMPORTANT: Regional terms like "Asia" should expand to all countries in that region
            region_keywords = {
                'china': ['china', 'chinese', 'prc', "people's republic"],
                'united states': ['united states', 'usa', 'u.s.', 'u.s.a', 'america', 'american'],
                'japan': ['japan', 'japanese'],
                'korea': ['korea', 'korean', 'south korea'],
                'india': ['india', 'indian'],
                'united kingdom': ['united kingdom', 'uk', 'u.k.', 'britain', 'british', 'england', 'english', 'scotland', 'wales'],
                'germany': ['germany', 'german', 'deutschland'],
                'france': ['france', 'french'],
                'italy': ['italy', 'italian'],
                'spain': ['spain', 'spanish'],
                'canada': ['canada', 'canadian'],
                'australia': ['australia', 'australian'],
                'brazil': ['brazil', 'brazilian'],
                'mexico': ['mexico', 'mexican'],
                'switzerland': ['switzerland', 'swiss'],
                'singapore': ['singapore'],
                'eu5': ['eu5', 'france', 'germany', 'italy', 'spain', 'united kingdom'],
                'other europe': ['europe', 'european', 'netherlands', 'belgium', 'austria', 'sweden', 'norway', 'denmark', 'finland', 'poland', 'portugal', 'ireland', 'czech', 'greece', 'hungary'],
                # Asia/APAC should match ALL Asian countries including major ones like Japan, China, Singapore, Korea, India
                'asia': ['asia', 'asian', 'apac', 'asia pacific', 'japan', 'china', 'singapore', 'korea', 'india', 'taiwan', 'thailand', 'vietnam', 'indonesia', 'malaysia', 'philippines', 'hong kong', 'australia', 'new zealand', 'other asia pacific'],
                'other asia pacific': ['asia', 'asian', 'pacific', 'apac', 'japan', 'china', 'singapore', 'korea', 'india', 'taiwan', 'thailand', 'vietnam', 'indonesia', 'malaysia', 'philippines', 'hong kong', 'australia', 'new zealand'],
                'latin america': ['latin america', 'south america', 'argentina', 'chile', 'colombia', 'peru', 'venezuela', 'brazil', 'mexico'],
                'middle east & north africa (mena)': ['middle east', 'mena', 'saudi', 'uae', 'united arab emirates', 'israel', 'egypt', 'turkey', 'iran', 'iraq', 'qatar', 'kuwait', 'bahrain', 'oman', 'morocco', 'algeria', 'tunisia'],
                # North America should include USA, Canada, Mexico
                'north america': ['north america', 'united states', 'usa', 'canada', 'mexico', 'america'],
                # Europe should include EU5 countries and others
                'europe': ['europe', 'european', 'eu5', 'france', 'germany', 'italy', 'spain', 'united kingdom', 'uk', 'netherlands', 'belgium', 'austria', 'sweden', 'norway', 'denmark', 'finland', 'poland', 'portugal', 'ireland', 'switzerland', 'other europe']
            }

            # Normalize region filter for case-insensitive matching
            region_filter_lower = [r.lower().strip() for r in ctx.deps.region_filter]
            logger.info(f"🌍 [REGION] Filtering {initial_results_count} results by region(s): {ctx.deps.region_filter}")

            # Expand region filter with keywords
            expanded_keywords = set()
            for region in region_filter_lower:
                expanded_keywords.add(region)
                # Check if this region has keyword mappings
                for canonical, keywords in region_keywords.items():
                    if region == canonical or region in keywords:
                        expanded_keywords.update(keywords)
                        break
            logger.info(f"🌍 [REGION] Expanded keywords for matching: {list(expanded_keywords)[:10]}")

            # Log sample of country_region values for debugging (first 5 unique values)
            sample_regions = set()
            for r in results[:20]:
                cr = r.get('metadata', {}).get('country_region', '')
                if cr:
                    sample_regions.add(cr)
            if sample_regions:
                logger.info(f"🌍 [REGION] Sample country_region values in results: {list(sample_regions)[:5]}")

            for r in results:
                metadata = r.get('metadata', {})
                country_region_str = metadata.get('country_region', '')
                if country_region_str:
                    # Case-insensitive matching: check if any of the expanded keywords appear in the country_region string
                    country_region_lower = country_region_str.lower()
                    matched = False
                    for keyword in expanded_keywords:
                        if keyword in country_region_lower:
                            filtered_results.append(r)
                            matched = True
                            break

            if filtered_results:
                logger.info(f"🌍 [REGION] Filtered {initial_results_count} → {len(filtered_results)} results matching region(s): {ctx.deps.region_filter}")

                # For "latest" queries with region filter, sort by date after filtering
                # Only do this if there's no therapeutic area filter (which has its own date sorting)
                has_therapeutic_area_filter_check = hasattr(ctx.deps, 'therapeutic_area_filter') and ctx.deps.therapeutic_area_filter
                if is_latest_query and not has_therapeutic_area_filter_check:
                    from datetime import datetime
                    dated_results = []
                    for r in filtered_results:
                        try:
                            metadata = r.get('metadata', {})
                            post_date = metadata.get('post_date', '')
                            if post_date:
                                parsed_date = datetime.strptime(post_date, '%Y-%m-%d')
                                r['parsed_date'] = parsed_date
                                dated_results.append(r)
                        except ValueError:
                            continue

                    if dated_results:
                        dated_results.sort(key=lambda x: x['parsed_date'], reverse=True)
                        # Need unique patents based on requested_result_limit (default 3)
                        target_unique = requested_result_limit if requested_result_limit else 3
                        results = []
                        seen_patents = set()
                        for r in dated_results:
                            ip_id = r.get('metadata', {}).get('ip_id', r.get('metadata', {}).get('ip_title', 'Unknown'))
                            if ip_id not in seen_patents:
                                seen_patents.add(ip_id)
                            results.append(r)
                            if len(seen_patents) >= target_unique and len(results) >= target_unique * 3:
                                break
                        logger.info(f"🌍 [REGION] Sorted and limited to {len(results)} results with {len(seen_patents)} unique patents (requested: {requested_result_limit})")
                    else:
                        results = filtered_results
                else:
                    results = filtered_results
            else:
                logger.warning(f"🌍 [REGION] No results matched region filter: {ctx.deps.region_filter}")
                # Log what regions were found in results for debugging
                all_regions = set()
                for r in results:
                    cr = r.get('metadata', {}).get('country_region', '')
                    if cr:
                        all_regions.add(cr)
                if all_regions:
                    logger.warning(f"🌍 [REGION] Regions found in results: {list(all_regions)[:10]}")
                results = []

        # Filter by therapeutic area if specified (therapeutic_area is stored as comma-separated string)
        if hasattr(ctx.deps, 'therapeutic_area_filter') and ctx.deps.therapeutic_area_filter and results:
            initial_results_count = len(results)
            filtered_results = []

            for r in results:
                metadata = r.get('metadata', {})
                therapeutic_area_str = metadata.get('therapeutic_area', '')
                ip_title = metadata.get('ip_title', 'Unknown')[:50]
                
                # Log the actual metadata for debugging

                
                matched = False
                if therapeutic_area_str and therapeutic_area_str.strip():
                    # Check if any of the requested therapeutic areas appear in the comma-separated string
                    # therapeutic_area_str might be like "Hematology / Coagulation, Oncology"
                    # Split by comma and check each area individually for better matching
                    patent_areas = [area.strip() for area in therapeutic_area_str.split(',')]

                    # Keyword mapping for flexible matching with hierarchical relationships
                    # Based on ScienceBridge Filter List - parent categories should match all subcategories
                    therapeutic_area_keywords = {
                        # Oncology includes all cancer subtypes
                        'Oncology': [
                            'oncology', 'cancer', 'cancers', 'carcinoma', 'tumor', 'tumour', 'malignancy', 'neoplasm',
                            # Oncology subcategories
                            'bladder cancer', 'breast cancer', 'colorectal cancer', 'colon cancer', 'rectal cancer',
                            'kidney cancer', 'renal cell', 'renal cancer', 'lung cancer', 'lymphoma',
                            'pancreatic cancer', 'prostate cancer', 'skin cancer', 'melanoma',
                            'uterine cancer', 'ovarian cancer', 'cervical cancer', 'other cancers',
                            'leukemia', 'leukaemia', 'myeloma', 'sarcoma', 'glioma', 'glioblastoma',
                            'hepatocellular', 'liver cancer', 'gastric cancer', 'stomach cancer',
                            'esophageal cancer', 'head and neck cancer', 'thyroid cancer', 'brain cancer'
                        ],
                        'Hematology / Coagulation': [
                            'hematology', 'haematology', 'coagulation', 'blood', 'clotting',
                            'hemophilia', 'haemophilia', 'anemia', 'anaemia', 'thrombosis',
                            'bleeding', 'platelet', 'hemostasis', 'haemostasis'
                        ],
                        'Cardiovascular': [
                            'cardiovascular', 'cardiac', 'heart', 'vascular', 'circulatory',
                            'coronary', 'myocardial', 'atrial', 'ventricular', 'arrhythmia',
                            'hypertension', 'atherosclerosis', 'stroke', 'ischemic'
                        ],
                        'Neurology (neurodegenerative diseases)': [
                            'neurology', 'neurological', 'neurodegenerative', 'alzheimer',
                            'parkinson', 'dementia', 'brain', 'neural', 'huntington',
                            'als', 'amyotrophic lateral sclerosis', 'multiple sclerosis', 'ms',
                            'neuropathy', 'epilepsy', 'seizure'
                        ],
                        'Autoimmune / Immunology': [
                            'autoimmune', 'immunology', 'immune', 'immunotherapy',
                            'immunodeficiency', 'allergy', 'allergic', 'inflammation',
                            'inflammatory', 'crohn', 'ulcerative colitis', 'ibd'
                        ],
                        'Infectious Disease (viral & non-viral)': [
                            'infectious', 'infection', 'viral', 'virus', 'bacterial', 'bacteria',
                            'pathogen', 'antimicrobial', 'antibiotic', 'antiviral', 'antifungal',
                            'hiv', 'hepatitis', 'tuberculosis', 'tb', 'malaria', 'covid', 'influenza'
                        ],
                        'Pulmonary / Respiratory': [
                            'pulmonary', 'respiratory', 'lung', 'asthma', 'copd',
                            'breathing', 'respiratory tract', 'bronchial', 'airway',
                            'fibrosis', 'pneumonia'
                        ],
                        'Gastrointestinal': [
                            'gastrointestinal', 'gi', 'digestive', 'stomach', 'intestinal',
                            'bowel', 'colon', 'liver', 'hepatic', 'pancreas', 'pancreatic',
                            'esophageal', 'gastric'
                        ],
                        'Renal / Urologic': [
                            'renal', 'kidney', 'nephrology', 'urologic', 'urology',
                            'urinary', 'bladder', 'dialysis', 'glomerular'
                        ],
                        'Musculoskeletal': [
                            'musculoskeletal', 'muscle', 'skeletal', 'bone', 'orthopedic',
                            'orthopaedic', 'joint', 'cartilage', 'osteoporosis', 'arthritis'
                        ],
                        'Dermatology': [
                            'dermatology', 'skin', 'dermal', 'cutaneous', 'psoriasis',
                            'eczema', 'atopic dermatitis', 'wound healing'
                        ],
                        'Ophthalmology': [
                            'ophthalmology', 'eye', 'retinal', 'vision', 'ocular',
                            'glaucoma', 'cataract', 'macular', 'corneal', 'optic'
                        ],
                        'Endocrine / Metabolism': [
                            'endocrine', 'metabolism', 'metabolic', 'diabetes', 'diabetic',
                            'hormone', 'thyroid', 'insulin', 'obesity', 'lipid'
                        ],
                        'Psychiatry / Mental Health': [
                            'psychiatry', 'mental health', 'depression', 'anxiety',
                            'schizophrenia', 'bipolar', 'psychiatric', 'mood disorder',
                            'ptsd', 'ocd', 'adhd', 'autism'
                        ],
                        'Pain / Analgesia / Anesthesiology': [
                            'pain', 'analgesia', 'anesthesia', 'anaesthesia', 'analgesic',
                            'anesthetic', 'anaesthetic', 'nociceptive', 'neuropathic pain'
                        ],
                        'Rheumatology': [
                            'rheumatology', 'rheumatoid', 'arthritis', 'lupus',
                            'autoimmune arthritis', 'spondylitis', 'fibromyalgia'
                        ],
                        'Rare Diseases / Orphan Diseases': [
                            'rare disease', 'orphan disease', 'rare disorder', 'orphan disorder',
                            'genetic disorder', 'inherited disorder', 'lysosomal', 'metabolic disorder'
                        ],
                        'Vaccines': [
                            'vaccine', 'vaccination', 'immunization', 'immunisation',
                            'prophylactic', 'adjuvant'
                        ],
                        "Women's Health": [
                            "women's health", 'womens health', 'gynecology', 'gynaecology',
                            'obstetrics', 'maternal', 'reproductive', 'fertility',
                            'menopause', 'endometriosis', 'pcos'
                        ]
                    }

                    for requested_area in ctx.deps.therapeutic_area_filter:
                        # First try exact match
                        for patent_area in patent_areas:
                            if requested_area.lower() == patent_area.lower():
                                filtered_results.append(r)
                                matched = True
                                break

                        # If no exact match, try keyword-based matching
                        if not matched:
                            keywords = therapeutic_area_keywords.get(requested_area, [requested_area.lower()])
                            # Also add the requested area itself as a keyword
                            keywords_lower = [k.lower() for k in keywords]

                            for patent_area in patent_areas:
                                patent_area_lower = patent_area.lower().strip()
                                for keyword in keywords_lower:
                                    if keyword in patent_area_lower:
                                        filtered_results.append(r)
                                        matched = True
                                        break
                                if matched:
                                    break

                        if matched:
                            break

                    if not matched:
                        pass  # No match found
                else:
                    # Fallback: check document text for therapeutic area keywords

                    document_text = r.get('document', '').lower()
                    
                    # Map therapeutic areas to their keywords with hierarchical relationships
                    # (same comprehensive mapping as above for consistency)
                    therapeutic_area_keywords = {
                        'Oncology': [
                            'oncology', 'cancer', 'cancers', 'carcinoma', 'tumor', 'tumour', 'malignancy', 'neoplasm',
                            'bladder cancer', 'breast cancer', 'colorectal cancer', 'colon cancer', 'rectal cancer',
                            'kidney cancer', 'renal cell', 'renal cancer', 'lung cancer', 'lymphoma',
                            'pancreatic cancer', 'prostate cancer', 'skin cancer', 'melanoma',
                            'uterine cancer', 'ovarian cancer', 'cervical cancer', 'other cancers',
                            'leukemia', 'leukaemia', 'myeloma', 'sarcoma', 'glioma', 'glioblastoma',
                            'hepatocellular', 'liver cancer', 'gastric cancer', 'stomach cancer',
                            'esophageal cancer', 'head and neck cancer', 'thyroid cancer', 'brain cancer'
                        ],
                        'Hematology / Coagulation': [
                            'hematology', 'haematology', 'coagulation', 'blood', 'clotting',
                            'hemophilia', 'haemophilia', 'anemia', 'anaemia', 'thrombosis',
                            'bleeding', 'platelet', 'hemostasis', 'haemostasis'
                        ],
                        'Cardiovascular': [
                            'cardiovascular', 'cardiac', 'heart', 'vascular', 'circulatory',
                            'coronary', 'myocardial', 'atrial', 'ventricular', 'arrhythmia',
                            'hypertension', 'atherosclerosis', 'stroke', 'ischemic'
                        ],
                        'Neurology (neurodegenerative diseases)': [
                            'neurology', 'neurological', 'neurodegenerative', 'alzheimer',
                            'parkinson', 'dementia', 'brain', 'neural', 'huntington',
                            'als', 'amyotrophic lateral sclerosis', 'multiple sclerosis', 'ms',
                            'neuropathy', 'epilepsy', 'seizure'
                        ],
                        'Autoimmune / Immunology': [
                            'autoimmune', 'immunology', 'immune', 'immunotherapy',
                            'immunodeficiency', 'allergy', 'allergic', 'inflammation',
                            'inflammatory', 'crohn', 'ulcerative colitis', 'ibd'
                        ],
                        'Infectious Disease (viral & non-viral)': [
                            'infectious', 'infection', 'viral', 'virus', 'bacterial', 'bacteria',
                            'pathogen', 'antimicrobial', 'antibiotic', 'antiviral', 'antifungal',
                            'hiv', 'hepatitis', 'tuberculosis', 'tb', 'malaria', 'covid', 'influenza'
                        ],
                        'Pulmonary / Respiratory': [
                            'pulmonary', 'respiratory', 'lung', 'asthma', 'copd',
                            'breathing', 'respiratory tract', 'bronchial', 'airway',
                            'fibrosis', 'pneumonia'
                        ],
                        'Gastrointestinal': [
                            'gastrointestinal', 'gi', 'digestive', 'stomach', 'intestinal',
                            'bowel', 'colon', 'liver', 'hepatic', 'pancreas', 'pancreatic',
                            'esophageal', 'gastric'
                        ],
                        'Renal / Urologic': [
                            'renal', 'kidney', 'nephrology', 'urologic', 'urology',
                            'urinary', 'bladder', 'dialysis', 'glomerular'
                        ],
                        'Musculoskeletal': [
                            'musculoskeletal', 'muscle', 'skeletal', 'bone', 'orthopedic',
                            'orthopaedic', 'joint', 'cartilage', 'osteoporosis', 'arthritis'
                        ],
                        'Dermatology': [
                            'dermatology', 'skin', 'dermal', 'cutaneous', 'psoriasis',
                            'eczema', 'atopic dermatitis', 'wound healing'
                        ],
                        'Ophthalmology': [
                            'ophthalmology', 'eye', 'retinal', 'vision', 'ocular',
                            'glaucoma', 'cataract', 'macular', 'corneal', 'optic'
                        ],
                        'Endocrine / Metabolism': [
                            'endocrine', 'metabolism', 'metabolic', 'diabetes', 'diabetic',
                            'hormone', 'thyroid', 'insulin', 'obesity', 'lipid'
                        ],
                        'Psychiatry / Mental Health': [
                            'psychiatry', 'mental health', 'depression', 'anxiety',
                            'schizophrenia', 'bipolar', 'psychiatric', 'mood disorder',
                            'ptsd', 'ocd', 'adhd', 'autism'
                        ],
                        'Pain / Analgesia / Anesthesiology': [
                            'pain', 'analgesia', 'anesthesia', 'anaesthesia', 'analgesic',
                            'anesthetic', 'anaesthetic', 'nociceptive', 'neuropathic pain'
                        ],
                        'Rheumatology': [
                            'rheumatology', 'rheumatoid', 'arthritis', 'lupus',
                            'autoimmune arthritis', 'spondylitis', 'fibromyalgia'
                        ],
                        'Rare Diseases / Orphan Diseases': [
                            'rare disease', 'orphan disease', 'rare disorder', 'orphan disorder',
                            'genetic disorder', 'inherited disorder', 'lysosomal', 'metabolic disorder'
                        ],
                        'Vaccines': [
                            'vaccine', 'vaccination', 'immunization', 'immunisation',
                            'prophylactic', 'adjuvant'
                        ],
                        "Women's Health": [
                            "women's health", 'womens health', 'gynecology', 'gynaecology',
                            'obstetrics', 'maternal', 'reproductive', 'fertility',
                            'menopause', 'endometriosis', 'pcos'
                        ]
                    }
                    
                    for requested_area in ctx.deps.therapeutic_area_filter:
                        # Get keywords for this therapeutic area
                        area_keywords = therapeutic_area_keywords.get(requested_area, [])
                        # Also check if the area name itself appears (e.g., "Primary Therapeutic Area: Hematology / Coagulation")
                        area_name_parts = requested_area.lower().split(' / ')
                        area_keywords.extend(area_name_parts)
                        
                        # Check if any keyword appears in document (using word boundaries for better matching)
                        for keyword in area_keywords:
                            pattern = r'\b' + re.escape(keyword) + r'\b'
                            if re.search(pattern, document_text):
                                filtered_results.append(r)
                                matched = True
                                # logger.info(f"🏥 [THERAPEUTIC AREA] ✅ Matched via document text for '{ip_title}' (found keyword: '{keyword}', therapeutic area: {requested_area})")
                                break
                        if matched:
                            break
                    
                    if not matched:
                        pass  # No match in metadata or document text
            if filtered_results:


                # ALWAYS sort filtered results by date for latest queries
                if is_latest_query:
                    from datetime import datetime
                    dated_results = []
                    for r in filtered_results:
                        try:
                            metadata = r.get('metadata', {})
                            post_date = metadata.get('post_date', '')
                            if post_date:
                                # Try to parse the date
                                try:
                                    if len(post_date) == 10 and post_date[4] == '-' and post_date[7] == '-':
                                        parsed_date = datetime.strptime(post_date, '%Y-%m-%d')
                                    else:
                                        normalized_date = ctx.deps.operations.normalize_date_to_iso(post_date)
                                        if normalized_date:
                                            parsed_date = datetime.strptime(normalized_date, '%Y-%m-%d')
                                        else:
                                            continue
                                    r['parsed_date'] = parsed_date
                                    dated_results.append(r)
                                except ValueError:
                                    continue
                        except (ValueError, AttributeError):
                            continue

                    if dated_results:
                        # Sort by date descending (most recent first)
                        dated_results.sort(key=lambda x: x['parsed_date'], reverse=True)

                        # Count unique patents in dated_results
                        unique_patent_titles = set(r.get('metadata', {}).get('ip_title', 'Unknown') for r in dated_results)
                        logger.info(f"📅 [LATEST] Found {len(unique_patent_titles)} unique patents in {len(dated_results)} dated results")

                        # For latest queries, we need to return enough UNIQUE patents, not just chunks
                        # So we need to iterate through sorted results and pick until we have enough unique patents
                        results = []
                        seen_patents = set()
                        # We want at least requested_result_limit unique patents (default 3), but fetch more chunks for context
                        target_unique_patents = requested_result_limit if requested_result_limit else 3

                        for r in dated_results:
                            ip_id = r.get('metadata', {}).get('ip_id', r.get('metadata', {}).get('ip_title', 'Unknown'))
                            if ip_id not in seen_patents:
                                seen_patents.add(ip_id)
                            results.append(r)
                            # Once we have enough unique patents, we can stop (but include some extra chunks for context)
                            if len(seen_patents) >= target_unique_patents and len(results) >= target_unique_patents * 3:
                                break

                        logger.info(f"📅 [LATEST] Sorted {len(dated_results)} results by date, returning {len(results)} results with {len(seen_patents)} unique patents (requested: {requested_result_limit})")
                        if results:
                            logger.info(f"📅 [LATEST] Most recent: {results[0]['metadata'].get('post_date', 'unknown')} - {results[0]['metadata'].get('ip_title', 'unknown')[:50]}")
                    else:
                        limit_to_return = max(requested_result_limit, 10) if requested_result_limit else 25
                        results = filtered_results[:limit_to_return]
                        logger.warning(f"📅 [LATEST] Could not parse dates, returning first {len(results)} results unsorted")
                else:
                    # Not a latest query, just limit results
                    results = filtered_results[:25]
                    logger.info(f"📊 Returning {len(results)} therapeutic area filtered results")
            else:

                # Log detailed info about the results that didn't match
                for i, r in enumerate(results[:3]):
                    metadata = r.get('metadata', {})

                results = []

        logger.info(f"🔍 Raw search results count: {len(results) if results else 0}")
        if results:
            logger.info(f"📊 Sample search results (first 3):")
            for i, result in enumerate(results[:3]):  # Log first 3 results
                metadata = result.get('metadata', {})
                title = metadata.get('ip_title', 'No title')
                university = metadata.get('university', 'No university')
                sector = metadata.get('sector', 'No sector')
                distance = result.get('distance', 'N/A')
                logger.info(f"   Result {i+1}: distance={distance}")
                logger.info(f"      Title: {title[:60]}{'...' if len(title) > 60 else ''}")
                logger.info(f"      University: {university}")
                logger.info(f"      Sector: {sector}")
                logger.info(f"      Document preview: {result.get('document', '')[:100]}{'...' if len(result.get('document', '')) > 100 else ''}")
        else:
            logger.warning(f"⚠️  No raw results returned from ChromaDB search")

        if not results:
            logger.warning(f"❌ No results found in collection '{ctx.deps.collection_name}' for query: '{enhanced_query}'")
            return RAGResult(
                found=False,
                results=[],
                summary="No relevant information found in the patent database.",
                context_used=context_used,
                personalized=personalized
            )

        # Check relevance using more lenient threshold (2.0 instead of 0.9 - distances can be higher)
        # ChromaDB cosine distances can be 0-2, so 2.0 is very permissive for debugging
        threshold = 2.0
        logger.info(f"🎯 Applying relevance threshold: {threshold}")
        # Handle None distances - if distance is None, include the result (it might be from get() without ranking)
        relevant_results = [r for r in results if (r.get('distance') is None) or (r.get('distance', 1.0) < threshold)]

        logger.info(f"📊 Relevant results after threshold filter: {len(relevant_results)} / {len(results)}")
        if results:
            all_distances = [r.get('distance', 'N/A') for r in results[:5]]
            logger.info(f"📏 Sample distances: {all_distances}")

        if not relevant_results and results:
            # Log what distances we're getting
            distances = [r.get('distance', 'N/A') for r in results[:5]]
            logger.warning(f"❌ All results filtered out by threshold {threshold}. Top 5 distances: {distances}")

            # For debugging, let's temporarily use ALL results if none pass threshold
            logger.warning(f"🔧 DEBUG: Using all {len(results)} results for debugging (ignoring threshold)")
            relevant_results = results

        if not relevant_results:
            return RAGResult(
                found=False,
                results=[],
                summary="No relevant patents found in our database",
                context_used=context_used,
                personalized=personalized
            )

        # Enhanced deduplicate results with context awareness
        unique_patents = {}
        for result in relevant_results:
            metadata = result.get('metadata', {})
            ip_title = metadata.get('ip_title', 'Unknown Title')

            # Boost relevance if patent was previously discussed using configurable boost
            relevance_boost = 0.0
            if use_context and ctx.deps.conversation_context:
                if ip_title in ctx.deps.conversation_context.discussed_patents:
                    relevance_boost = ctx.deps.config.context_boost_score
                    logger.info(f"🎯 Boosting previously discussed patent: {ip_title}")

            # Handle None distances (from get() without semantic ranking)
            raw_distance = result.get('distance')
            if raw_distance is None:
                distance = 1.0 - relevance_boost  # Default distance if not ranked
            else:
                distance = raw_distance - relevance_boost

            if ip_title not in unique_patents:
                unique_patents[ip_title] = {
                    'metadata': metadata,
                    'documents': [result.get('document', '')],
                    'best_distance': distance,
                    'chunk_count': 1,
                    'context_boosted': relevance_boost > 0
                }
            else:
                # Add document chunk to existing patent
                unique_patents[ip_title]['documents'].append(result.get('document', ''))
                # Keep the best (lowest) distance score
                # Handle None distances - if current best_distance is None, always update
                current_best = unique_patents[ip_title]['best_distance']
                if current_best is None or (distance is not None and distance < current_best):
                    unique_patents[ip_title]['best_distance'] = distance
                unique_patents[ip_title]['chunk_count'] += 1
                if relevance_boost > 0:
                    unique_patents[ip_title]['context_boosted'] = True

        # Sort by relevance (considering context boosts)
        # Handle None distances by treating them as high distance (low relevance)
        unique_patents = dict(sorted(unique_patents.items(),
                                   key=lambda x: x[1]['best_distance'] if x[1]['best_distance'] is not None else float('inf')))

        logger.info(f"📊 Deduplicated to {len(unique_patents)} unique patents from {len(relevant_results)} chunks")
        
        # CRITICAL: Never return just 1 patent - ensure we have at least 3 unique patents
        MIN_UNIQUE_PATENTS = 3
        if len(unique_patents) < MIN_UNIQUE_PATENTS and len(relevant_results) > 0:
            logger.warning(f"⚠️ Only found {len(unique_patents)} unique patent(s), need at least {MIN_UNIQUE_PATENTS}. Fetching more results...")
            # Try to fetch more chunks to get more unique patents
            # Expand the search to get more diverse results
            try:
                # Fetch more results with a higher limit
                expanded_results = ctx.deps.operations.similarity_search(
                    collection_name=ctx.deps.collection_name,
                    query_text=enhanced_query,
                    n_results=min(50, ctx.deps.config.max_search_results * 3),  # Fetch more for diversity
                    where=where_filter
                )
                if expanded_results:
                    # Add new unique patents from expanded results
                    for r in expanded_results:
                        ip_title = r.get('metadata', {}).get('ip_title', 'Unknown')
                        if ip_title not in unique_patents:
                            unique_patents[ip_title] = {
                                'metadata': r.get('metadata', {}),
                                'documents': [r.get('document', '')],
                                'best_distance': r.get('distance'),
                                'chunk_count': 1,
                                'context_boosted': False
                            }
                            if len(unique_patents) >= MIN_UNIQUE_PATENTS:
                                break
                    logger.info(f"✅ Expanded search found {len(unique_patents)} unique patents total")
            except Exception as e:
                logger.warning(f"⚠️ Failed to expand search for more patents: {e}")
        
        # If we still have less than MIN_UNIQUE_PATENTS, log a warning but continue
        if len(unique_patents) < MIN_UNIQUE_PATENTS:
            logger.warning(f"⚠️ WARNING: Only {len(unique_patents)} unique patent(s) found (minimum recommended: {MIN_UNIQUE_PATENTS}). Results may be limited.")
        
        # CRITICAL FIX: Fetch ALL chunks for each identified patent to ensure complete information
        # This prevents missing critical data like "Companies Interested" that might be in non-similar chunks
        logger.info(f"🔍 Fetching all chunks for {len(unique_patents)} identified patents...")
        for ip_title in list(unique_patents.keys()):
            try:
                all_chunks = ctx.deps.operations.get_all_chunks_for_patent(
                    collection_name=ctx.deps.collection_name,
                    ip_title=ip_title
                )
                
                if all_chunks:
                    # Replace with complete chunk set
                    all_documents = [chunk.get('document', '') for chunk in all_chunks]
                    unique_patents[ip_title]['documents'] = all_documents
                    unique_patents[ip_title]['chunk_count'] = len(all_chunks)
                    logger.info(f"✅ Loaded {len(all_chunks)} total chunks for: {ip_title[:50]}...")
                else:
                    logger.warning(f"⚠️ No chunks retrieved for patent: {ip_title[:50]}...")
            except Exception as e:
                logger.warning(f"⚠️ Failed to fetch all chunks for {ip_title[:50]}...: {e}")
                # Continue with the chunks we already have from similarity search

        # Log final patent results
        if unique_patents:
            logger.info(f"🎯 Final unique patents selected:")
            for i, (ip_title, patent_data) in enumerate(list(unique_patents.items())[:3]):
                logger.info(f"   Patent {i+1}: {ip_title[:50]}{'...' if len(ip_title) > 50 else ''}")
                logger.info(f"      Distance: {patent_data['best_distance']}")
                logger.info(f"      University: {patent_data['metadata'].get('university', 'N/A')}")
                logger.info(f"      Chunks: {patent_data['chunk_count']}")
                logger.info(f"      Context Boosted: {patent_data['context_boosted']}")

        # Convert to list format for results with complete metadata
        # For "latest" queries, use the requested_result_limit (default 3)
        # For other queries, allow up to 10 results
        # CRITICAL: Never return less than 3 results
        MIN_RESULTS = 3
        if is_latest_query:
            max_results = max(MIN_RESULTS, requested_result_limit if requested_result_limit else 3)
            logger.info(f"📅 [LATEST] Limiting final results to {max_results} (requested: {requested_result_limit}, minimum: {MIN_RESULTS})")
        else:
            max_results = max(MIN_RESULTS, 10)
        
        # Ensure we have at least MIN_RESULTS patents available
        available_patents = len(unique_patents)
        if available_patents < MIN_RESULTS:
            logger.warning(f"⚠️ WARNING: Only {available_patents} unique patent(s) available (minimum: {MIN_RESULTS}). Returning all available patents.")
            max_results = available_patents  # Return all we have
        
        results_list = []
        for i, (ip_title, patent_data) in enumerate(unique_patents.items()):
            if i >= max_results:
                logger.info(f"📊 Limiting results to {max_results} patents (found {len(unique_patents)} total)")
                break
            metadata = patent_data['metadata']
            result_entry = {
                'metadata': {
                    'ip_id': metadata.get('ip_id', ''),
                    'ip_title': metadata.get('ip_title', ip_title),
                    'ip_url': metadata.get('ip_url', ''),
                    'university': metadata.get('university', ''),
                    'post_date': metadata.get('post_date', ''),
                    'main_sector': metadata.get('main_sector', ''),
                    'therapeutic_area': metadata.get('therapeutic_area', ''),
                    'chunk_index': metadata.get('chunk_index', 0),
                    'total_chunks': metadata.get('total_chunks', 0)
                },
                'document': ' '.join(patent_data['documents']),
                'distance': patent_data['best_distance'],
                'chunk_count': patent_data['chunk_count'],
                'context_boosted': patent_data['context_boosted']
            }
            results_list.append(result_entry)

        return RAGResult(
            found=True,
            results=results_list,
            summary="Found relevant patents - will be formatted by conversational AI",
            context_used=context_used,
            personalized=personalized,
            follow_up_suggestions=[],
            date_filter_requested=date_filter if date_filter else None,
            no_results_in_date_range=no_results_in_date_range
        )

    except Exception as e:
        logger.error(f"❌ RAG search error: {e}")
        return RAGResult(
            found=False,
            results=[],
            summary=f"RAG search encountered an error: {str(e)}",
            context_used=context_used,
            personalized=personalized
        )

async def web_search(ctx: RunContext[RAGDeps], query: str) -> WebSearchResult:
    """
    Use OpenAI's native web search tool via Responses API to perform web search and provide intelligent answers
    """
    try:
        logger.info(f"🌐 AI-powered web search using OpenAI's native web_search tool for: {query}")

        # Import OpenAI
        from openai import AsyncOpenAI
        import datetime

        # Initialize OpenAI client
        client = AsyncOpenAI()
        current_date = datetime.datetime.now().strftime("%B %d, %Y")
        
        # Use gpt-4o or gpt-5 for web search (configurable)
        model_name = ctx.deps.config.openai_model if hasattr(ctx.deps, 'config') else "gpt-4o"
        # For web search, prefer gpt-4o or gpt-5
        if model_name == "gpt-4o-mini":
            model_name = "gpt-4o"
        
        # Use Responses API with web_search tool
        # This is OpenAI's native web search implementation
        try:
            # Build the input prompt
            # For general questions, provide MAXIMUM length comprehensive answers
            input_prompt = f"""You are an AI assistant for ScienceBridge, a platform that helps users find and analyze life sciences and medical technology information.

**AUDIENCE CONTEXT:**
You are answering to a Harvard graduate topper with years of research experience and advanced medical knowledge. Provide responses at the highest academic and scientific level with exceptional depth, rigor, and sophistication.

Current date: {current_date}

The user is asking: {query}

**CRITICAL: PROVIDE MAXIMUM LENGTH RESPONSE**

Search the web and provide the LONGEST, MOST COMPREHENSIVE answer possible. Use the FULL token limit available. Include EVERYTHING:

- Extensive detailed explanations with maximum depth
- Deep scientific mechanisms, biochemical pathways, molecular interactions
- Complete historical context and background information
- All recent developments, current status, and future trends
- Important companies, research institutions, and key players
- Multiple perspectives, theories, and viewpoints
- Detailed examples, case studies, and real-world applications
- Related concepts, connections, and interdisciplinary information
- Clinical significance, practical implications, and applications
- Comprehensive analysis of all aspects and dimensions
- Every relevant detail, mechanism, pathway, and connection

Do NOT be concise. Do NOT summarize. Write the LONGEST response possible. Include ALL information you find. Always cite ALL your sources with clickable links."""

            # Use Responses API with web_search tool
            # Note: The Responses API is the recommended way to use web search
            try:
                response = await client.responses.create(
                    model=model_name,
                    tools=[
                        {
                            "type": "web_search",
                            # Optional: Add domain filtering for scientific sources
                            # "filters": {
                            #     "allowed_domains": [
                            #         "pubmed.ncbi.nlm.nih.gov",
                            #         "clinicaltrials.gov",
                            #         "www.who.int",
                            #         "www.cdc.gov",
                            #         "www.fda.gov"
                            #     ]
                            # }
                        }
                    ],
                    tool_choice="auto",  # Let model decide when to use web search
                    input=input_prompt,
                    include=["web_search_call.action.sources"]  # Include sources in response
                )
            except Exception as api_error:
                logger.warning(f"⚠️ Responses API call failed: {api_error}, falling back to Chat Completions")
                raise api_error  # Re-raise to trigger fallback
            
            # Extract the response text and citations
            output_text = ""
            citations = []
            sources = []
            
            # Process the response items
            # Check if response has items attribute (for streaming/non-streaming responses)
            response_items = []
            try:
                if hasattr(response, 'items'):
                    response_items = response.items
                elif hasattr(response, 'data'):
                    # Some API versions might return data directly
                    response_items = response.data if isinstance(response.data, list) else [response.data]
                elif isinstance(response, list):
                    response_items = response
                elif hasattr(response, 'output_text'):
                    # Direct access to output_text - Responses API might return it this way
                    output_text = response.output_text
                    logger.info(f"✅ Got output_text directly from response")
                    
                    # Try multiple ways to extract sources from Responses API
                    # Method 1: Check response.sources
                    if hasattr(response, 'sources'):
                        sources = response.sources if isinstance(response.sources, list) else []
                        logger.info(f"✅ Found {len(sources)} sources in response.sources")
                    
                    # Method 2: Check response.annotations
                    if hasattr(response, 'annotations'):
                        for annotation in response.annotations:
                            if hasattr(annotation, 'type') and annotation.type == "url_citation":
                                citations.append({
                                    "url": getattr(annotation, 'url', ''),
                                    "title": getattr(annotation, 'title', 'Source'),
                                    "start_index": getattr(annotation, 'start_index', 0),
                                    "end_index": getattr(annotation, 'end_index', 0)
                                })
                                logger.info(f"✅ Found citation: {getattr(annotation, 'title', 'Source')}")
                    
                    # Method 3: Extract URLs directly from output_text (Responses API might include URLs in text)
                    if not citations and not sources and output_text:
                        import re
                        url_pattern = r'https?://[^\s\)\]]+'
                        urls = re.findall(url_pattern, output_text)
                        if urls:
                            # Remove duplicates
                            seen = set()
                            unique_urls = []
                            for url in urls:
                                url = url.rstrip('.,;:!?)')
                                if url not in seen and url.startswith('http'):
                                    seen.add(url)
                                    unique_urls.append(url)
                            if unique_urls:
                                sources = unique_urls[:10]
                                logger.info(f"✅ Extracted {len(sources)} URLs from output_text")
                    
                    # Don't raise error - we have output_text, continue processing
                    # Set empty response_items so we skip the loop but still process sources
                    response_items = []
                elif hasattr(response, 'text'):
                    output_text = response.text
                    logger.info(f"✅ Got text directly from response")
                    response_items = []  # Skip items loop
                else:
                    # Log response structure for debugging
                    logger.warning(f"⚠️ Unexpected response format: {type(response)}, attributes: {dir(response)[:10]}")
                    # Try to get output_text if it exists as a property
                    if hasattr(response, '__dict__'):
                        logger.debug(f"Response dict keys: {list(response.__dict__.keys())[:10]}")
                    raise AttributeError(f"Response object has no 'items' attribute: {type(response)}")
            except AttributeError as attr_error:
                logger.warning(f"⚠️ Could not parse Responses API response: {attr_error}")
                raise attr_error  # Re-raise to trigger fallback
            
            for item in response_items:
                if hasattr(item, 'type'):
                    if item.type == "message" and (not hasattr(item, 'status') or item.status == "completed"):
                        if hasattr(item, 'content') and item.content:
                            for content_item in item.content:
                                if hasattr(content_item, 'text'):
                                    output_text = content_item.text
                                if hasattr(content_item, 'annotations'):
                                    for annotation in content_item.annotations:
                                        if annotation.type == "url_citation":
                                            citations.append({
                                                "url": annotation.url,
                                                "title": annotation.title,
                                                "start_index": annotation.start_index,
                                                "end_index": annotation.end_index
                                            })
                    
                    # Extract sources from web_search_call
                    if item.type == "web_search_call" and hasattr(item, 'action'):
                        if hasattr(item.action, 'sources'):
                            sources = item.action.sources if isinstance(item.action.sources, list) else []
            
            # Format results with citations - ensure URLs are properly extracted
            results = []
            if citations:
                for citation in citations[:10]:  # Get up to 10 sources
                    url = citation.get('url', '')
                    title = citation.get('title', 'Source')
                    if url:
                        results.append(f"{title} - {url}")
                    else:
                        results.append(title)
            elif sources:
                for source in sources[:10]:  # Get up to 10 sources
                    if isinstance(source, str):
                        # Check if it's already formatted as "Title - URL"
                        if " - http" in source or " - https" in source:
                            results.append(source)
                        else:
                            # It's just a URL or title, add it
                            results.append(source)
                    elif isinstance(source, dict):
                        url = source.get('url', '')
                        title = source.get('title', 'Source')
                        if url:
                            results.append(f"{title} - {url}")
                        else:
                            results.append(title)
            
            # If we have output_text but no results, try to extract URLs from the text
            # This is important when Responses API returns output_text directly without structured sources
            if not results and output_text:
                import re
                # Extract URLs from the output text - Responses API might include URLs in the text
                url_pattern = r'https?://[^\s\)\]]+'
                urls = re.findall(url_pattern, output_text)
                if urls:
                    # Remove duplicates while preserving order
                    seen = set()
                    unique_urls = []
                    for url in urls:
                        # Clean up URL (remove trailing punctuation)
                        url = url.rstrip('.,;:!?)')
                        if url not in seen:
                            seen.add(url)
                            unique_urls.append(url)
                    
                    for url in unique_urls[:10]:
                        results.append(f"Source - {url}")
                    logger.info(f"✅ Extracted {len(unique_urls)} URLs from output_text")
            
            if not results:
                results = [
                    f"Current information about {query} ({current_date})",
                    f"Recent developments and industry trends",
                    f"Latest research and regulatory updates"
                ]
            
            # Store usage data for admin tracking
            # Note: Responses API usage might be structured differently
            usage_data = {}
            if hasattr(response, 'usage'):
                usage_data = {
                    "prompt_tokens": getattr(response.usage, 'prompt_tokens', 0),
                    "completion_tokens": getattr(response.usage, 'completion_tokens', 0),
                    "total_tokens": getattr(response.usage, 'total_tokens', 0),
                    "cost": (getattr(response.usage, 'prompt_tokens', 0) * 0.00003 + 
                            getattr(response.usage, 'completion_tokens', 0) * 0.00006)  # GPT-4o pricing
                }
            
            # Store usage data in a global variable for later retrieval
            if not hasattr(web_search, '_last_usage'):
                web_search._last_usage = {}
            web_search._last_usage = usage_data
            
            logger.info(f"✅ Web search completed with {len(citations)} citations and {len(sources)} sources")
            logger.info(f"✅ Formatted {len(results)} results for return")
            if results:
                logger.info(f"✅ Sample results: {results[:2]}")
            else:
                logger.warning(f"⚠️ No results formatted - citations: {len(citations)}, sources: {len(sources)}, output_text length: {len(output_text) if output_text else 0}")
                # If we have output_text but no results, try one more time to extract URLs
                if output_text and not results:
                    import re
                    url_pattern = r'https?://[^\s\)\]]+'
                    urls = re.findall(url_pattern, output_text)
                    if urls:
                        seen = set()
                        for url in urls[:10]:
                            url = url.rstrip('.,;:!?)')
                            if url not in seen and url.startswith('http'):
                                seen.add(url)
                                results.append(f"Source - {url}")
                        logger.info(f"✅ Extracted {len(results)} URLs from output_text as fallback")
            
            return WebSearchResult(
                query=query,
                results=results,
                summary=output_text if output_text else "No results found."
            )
            
        except (AttributeError, TypeError, KeyError) as e:
            # Fallback: If Responses API is not available or returns unexpected format, try Chat Completions with web search models
            logger.warning(f"⚠️ Responses API not available or unexpected format ({e}), trying Chat Completions with web search model")
            
            # Use specialized web search models for Chat Completions
            if model_name == "gpt-4o":
                web_search_model = "gpt-4o-search-preview"
            elif model_name == "gpt-4o-mini":
                web_search_model = "gpt-4o-mini-search-preview"
            elif "gpt-5" in model_name.lower():
                web_search_model = "gpt-5-search-api"
            else:
                web_search_model = "gpt-4o-search-preview"
            
            system_prompt = f"""You are an AI assistant for ScienceBridge, a platform that helps users find and analyze life sciences and medical technology information. You provide current, web-style information.

**AUDIENCE CONTEXT:**
You are answering to a Harvard graduate topper with years of research experience and advanced medical knowledge. Provide responses at the highest academic and scientific level with exceptional depth, rigor, and sophistication.

Current date: {current_date}

When answering:
1. Provide COMPREHENSIVE, detailed responses with full context and explanations
2. Include all relevant recent developments and current status/trends
3. Use clear formatting with headers, bullet points, and structured sections
4. Include detailed explanations, multiple perspectives, and examples
5. Always cite ALL sources when using web search results
6. Provide thorough, in-depth information - be as detailed as possible

Format: Comprehensive analysis with detailed sections, multiple perspectives, and full context."""

            user_prompt = f"""Provide a COMPREHENSIVE, detailed answer about: {query}

Include thorough information about:
- Key recent developments and their significance
- Current status, trends, and market dynamics
- Important companies, research, and key players
- Detailed explanations, mechanisms, and context
- Multiple perspectives and examples
- Historical context and future implications

Provide as much detail as possible - be thorough and comprehensive."""

            # Web search models don't support temperature parameter
            response = await client.chat.completions.create(
                model=web_search_model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                max_tokens=16384  # Maximum tokens for comprehensive web search responses
                # Note: temperature parameter not supported by web search models
            )

            ai_response = response.choices[0].message.content

            # Store usage data for admin tracking
            usage_data = {
                "prompt_tokens": response.usage.prompt_tokens,
                "completion_tokens": response.usage.completion_tokens,
                "total_tokens": response.usage.total_tokens,
                "cost": (response.usage.prompt_tokens * 0.00003 + response.usage.completion_tokens * 0.00006)
            }
            
            if not hasattr(web_search, '_last_usage'):
                web_search._last_usage = {}
            web_search._last_usage = usage_data

            results = [
                f"Current information about {query} ({current_date})",
                f"Recent developments and industry trends",
                f"Latest research and regulatory updates"
            ]

            return WebSearchResult(
                query=query,
                results=results,
                summary=ai_response
            )

    except Exception as e:
        logger.error(f"❌ AI web search failed: {e}", exc_info=True)

        # Fallback to basic response
        import datetime
        current_date = datetime.datetime.now().strftime("%B %Y")

        fallback_summary = f"I apologize, but I'm currently unable to access the latest web information about {query}. "
        fallback_summary += f"This could be due to API limitations or connectivity issues. "
        fallback_summary += f"For the most current information about {query}, I recommend checking recent scientific journals, "
        fallback_summary += f"industry news sources, or official regulatory websites."

        return WebSearchResult(
            query=query,
            results=[f"Fallback response for {query} ({current_date})"],
            summary=fallback_summary
        )

async def process_chat_query(
    query: str,
    user_id: Optional[str] = None,
    conversation_id: Optional[str] = None,
    message_history: Optional[List[Dict[str, Any]]] = None,
    user_context: Optional[Dict[str, Any]] = None
) -> ChatResponse:
    """
    Main function to process a chat query with full context awareness and conversational AI

    Args:
        query: User's query
        user_id: Optional user ID for context management
        conversation_id: Optional conversation ID for context management
        message_history: Optional explicit message history

    Returns:
        Enhanced ChatResponse with the agent's response and context information
    """
    try:
        logger.info(f"🚀 Processing query: '{query[:50]}...' for user: {user_id}")

        # Initialize conversation service
        conversation_service = ConversationService()

        # Create or get conversation
        if user_id and not conversation_id:
            # Create new conversation
            conversation = await conversation_service.create_conversation(
                user_id=user_id,
                title=query[:50] + "..." if len(query) > 50 else query
            )
            conversation_id = conversation.id if conversation else None
            logger.info(f"🆕 Created new conversation: {conversation_id}")

        # Initialize dependencies
        deps = RAGDeps(conversation_id, user_id)
        
        # Store date filter from decision agent for use in RAG search
        deps.date_filter = None

        # Build conversation context from explicit message history
        conversation_history = []
        logger.info(f"🔍 [CONVERSATION] Starting conversation history loading")
        logger.info(f"🔍 [CONVERSATION] - message_history: {len(message_history) if message_history else 0}")
        logger.info(f"🔍 [CONVERSATION] - conversation_id: {conversation_id}")
        logger.info(f"🔍 [CONVERSATION] - user_id: {user_id}")
        
        if message_history:
            logger.info(f"📚 Using explicit message history: {len(message_history)} messages")
            conversation_history = message_history
        elif conversation_id and user_id:
            # Load conversation history directly from conversation service
            try:
                logger.info(f"🔍 [CONVERSATION] Loading from conversation service...")
                messages = await conversation_service.get_conversation_messages(
                    conversation_id=conversation_id,
                    user_id=user_id,
                    limit=20  # Get last 20 messages for better context
                )
                logger.info(f"🔍 [CONVERSATION] Retrieved {len(messages)} messages from database")
                
                # Convert messages to history format
                for msg in messages:
                    role = "user" if msg.role == "user" else "assistant"
                    conversation_history.append({
                        "role": role,
                        "content": msg.content,
                        "timestamp": msg.created_at.isoformat() if hasattr(msg, 'created_at') else None,
                        "metadata": getattr(msg, 'metadata', {})
                    })
                logger.info(f"📚 Loaded {len(conversation_history)} messages from conversation service")
            except Exception as e:
                logger.warning(f"⚠️ Could not load conversation history: {e}")
                # Fallback to the old method
                await deps.load_conversation_context()
                if hasattr(deps, 'conversation_context') and deps.conversation_context:
                    conversation_history = deps.conversation_context.recent_messages
                    logger.info(f"📚 Fallback: Loaded {len(conversation_history)} messages from deps")
        else:
            logger.warning(f"⚠️ No conversation_id or user_id provided for history loading")

        # Enhanced routing decision with context awareness
        context_for_decision = deps.conversation_context if hasattr(deps, 'conversation_context') else None
        
        # Debug logging for decision agent
        logger.info(f"🔍 [DECISION] Passing to decision agent:")
        logger.info(f"🔍 [DECISION] - Query: '{query}'")
        logger.info(f"🔍 [DECISION] - Conversation history length: {len(conversation_history)}")
        logger.info(f"🔍 [DECISION] - Conversation context: {context_for_decision is not None}")
        
        decision = await make_routing_decision(query, conversation_context=context_for_decision, conversation_history=conversation_history)
        logger.info(f"✅ Decision: {decision.query_type.value} (confidence: {decision.confidence:.2%})")
        
        # Store date filter from decision for use in RAG search
        if hasattr(decision, 'date_filter') and decision.date_filter:
            deps.date_filter = decision.date_filter
            logger.info(f"🕒 Date filter set: {decision.date_filter['start_date']} to {decision.date_filter['end_date']}")
        
        # Store region filter from decision for use in RAG search
        if hasattr(decision, 'region_filter') and decision.region_filter:
            deps.region_filter = decision.region_filter if isinstance(decision.region_filter, list) else [decision.region_filter]
            logger.info(f"🌍 Region filter set: {deps.region_filter}")
        else:
            deps.region_filter = None

        # Handle greetings with the old function, but use conversational AI for everything else
        if decision.query_type == QueryType.GREETING:
            response_text = get_greeting_response(user_context)
            source = "greeting"

        else:
            # Use conversational AI for all responses
            # Respect the decision agent's routing decision
            logger.info(f"🎯 Following decision agent routing: {decision.query_type.value}")

            # Initialize response variables
            search_results = []
            source = "general_knowledge"

            # Handle different routing decisions from decision agent
            if decision.query_type == QueryType.WEB_SEARCH:
                # Perform web search and return directly (no general response generator)
                logger.info(f"🌐 Performing web search for: '{query}' - returning directly")
                search_query = decision.enhanced_query or query
                web_result = await web_search(
                    RunContext(deps=deps, model=deps.model, usage=deps.usage),
                    search_query
                )
                source = "web_search"
                # Return web result directly - ensure it includes citations
                response_text = web_result.summary
                # Ensure sources are included in the response
                if web_result.results and len(web_result.results) > 0:
                    # Check if sources section already exists in summary
                    if "Sources:" not in response_text and "sources:" not in response_text.lower():
                        # Add sources section if not present
                        response_text += "\n\n---\n\n**Sources:**\n"
                        for i, source_item in enumerate(web_result.results[:10], 1):
                            if isinstance(source_item, str):
                                if " - http" in source_item or " - https" in source_item:
                                    parts = source_item.split(" - ", 1)
                                    title = parts[0] if len(parts) > 0 else f"Source {i}"
                                    url = parts[1] if len(parts) > 1 else source_item
                                    response_text += f"{i}. [{title}]({url})\n"
                                else:
                                    response_text += f"{i}. {source_item}\n"
                            else:
                                response_text += f"{i}. {source_item}\n"
                patent_ids = []
                patent_titles = []
                # Skip general response generator for web queries
                search_results = None

            elif decision.query_type == QueryType.COMBINED:
                # Perform both RAG and web search
                logger.info(f"🔄 Performing combined search (RAG + Web)")
                search_query = decision.enhanced_query or query
                
                # RAG search first to identify specific patents/IPs
                rag_result = await rag_search(
                    RunContext(deps=deps, model=deps.model, usage=deps.usage),
                    search_query,
                    use_context=True
                )
                
                # Build specific web search query based on RAG results and original query
                # This ensures web search is specifically about the patent/topic found
                web_search_query = search_query
                if rag_result.found and rag_result.results:
                    # Extract IP titles and key terms from RAG results to make web search more specific
                    ip_titles_from_rag = [r.get('metadata', {}).get('ip_title', '') for r in rag_result.results[:3] if r.get('metadata', {}).get('ip_title')]
                    if ip_titles_from_rag:
                        # Combine original query with specific IP titles for targeted web search
                        titles_str = ", ".join(ip_titles_from_rag[:2])  # Use top 2 IPs
                        web_search_query = f"{search_query} {titles_str} recent advancements research"
                        logger.info(f"🌐 Using specific web search query with IP context: '{web_search_query}'")
                
                # Web search - explicitly for this specific patent/topic
                web_result = await web_search(
                    RunContext(deps=deps, model=deps.model, usage=deps.usage),
                    web_search_query
                )
                
                # Combine results with web sources for proper citation
                search_results = []
                if rag_result.found:
                    search_results.extend(rag_result.results)
                # Include web summary AND sources for proper citation
                web_results_list = web_result.results if web_result.results else []
                search_results.append({
                    "web_summary": web_result.summary,
                    "web_results": web_results_list,
                    "web_query": web_search_query
                })
                source = "combined_search"

            elif decision.query_type in [QueryType.RAG_SEARCH]:
                # Check if this looks like a contextual reference (simple pattern matching, no extra LLM call needed)
                # The decision agent already handles routing, so we just check for contextual patterns
                contextual_patterns = ["the first one", "the second one", "second", "first", "last one", 
                                      "tell me more about that", "give me details for it", "whose the author", 
                                      "what about it", "this", "that", "it"]
                query_lower = query.lower()
                is_contextual_reference = any(pattern in query_lower for pattern in contextual_patterns) and conversation_history
                
                if is_contextual_reference:
                    # For contextual references, try to find the specific patent first
                    logger.info(f"🔗 Handling contextual reference - looking for specific IP technology")
                    
                    # Try to find the specific patent mentioned in conversation
                    specific_patent = await find_specific_patent_from_context(query, conversation_history, deps)
                
                    if specific_patent:
                        # Found the specific patent, use it directly
                        logger.info(f"✅ Found specific IP technology: {specific_patent.get('metadata', {}).get('ip_title', 'Unknown')}")
                        search_results = [specific_patent]
                        source = "patent_search"
                    else:
                        # Fallback to enhanced query search using decision agent's enhanced query
                        logger.info(f"🔍 Specific IP technology not found, using enhanced query from decision agent")
                        search_query = decision.enhanced_query or query
                        logger.info(f"🔧 Using enhanced query: '{search_query}'")
                        
                        # Perform patent search with enhanced query
                        rag_result = await rag_search(
                            RunContext(deps=deps, model=deps.model, usage=deps.usage),
                            search_query,
                            use_context=True
                        )
                        if rag_result.found:
                            search_results = rag_result.results
                            source = "patent_search"
                        else:
                            # Fallback to general response if no results found
                            response_text, _, _ = await generate_conversational_response(
                                query=search_query,
                                search_results=[],
                                conversation_history=conversation_history
                            )
                else:
                    # Regular RAG search (not contextual reference)
                    search_query = decision.enhanced_query or query
                    logger.info(f"🚀 Using enhanced query from decision agent: '{search_query}'")

                    rag_result = await rag_search(
                        RunContext(deps=deps, model=deps.model, usage=deps.usage),
                        search_query,
                        use_context=True
                    )
                    if rag_result.found:
                        search_results = rag_result.results
                        source = "patent_search"
                    else:
                        # No patents found in database
                        # IMPORTANT: Do NOT fall back to web search for patents!
                        # Patents should ONLY come from our RAG database, never from web
                        logger.info(f"❌ No IP technologies found in database for query: '{search_query}'")
                        search_results = []
                        source = "no_patents_found"

            elif decision.query_type == QueryType.GENERAL_QUESTION:
                # For general questions, ALWAYS perform web search to get current information
                logger.info(f"💡 Handling general knowledge question with web search")
                search_query = decision.enhanced_query or query
                web_result = await web_search(
                    RunContext(deps=deps, model=deps.model, usage=deps.usage),
                    search_query
                )
                source = "general_knowledge"
                # Add web search results to search_results for the LLM with sources for citations
                web_results_list = web_result.results if web_result.results else []
                logger.info(f"🌐 Web search completed: {len(web_results_list)} sources found")
                logger.info(f"🌐 Web search sources: {web_results_list[:3]}")  # Log first 3 for debugging
                search_results = [{
                    "web_summary": web_result.summary,
                    "web_results": web_results_list,
                    "web_query": search_query
                }]
                # General questions go through response generator to ensure citations are included

            # Handle direct returns for web queries (no general response generator)
            if decision.query_type == QueryType.WEB_SEARCH:
                # Web query already returned directly above, skip response generator
                logger.info(f"✅ Web query response returned directly (no general response generator)")
            else:
                # Prepare date filter information if available
                date_filter_info_to_pass = None
                if 'rag_result' in locals() and hasattr(rag_result, 'date_filter_requested'):
                    date_filter_info_to_pass = {
                        'date_filter_requested': rag_result.date_filter_requested,
                        'no_results_in_date_range': rag_result.no_results_in_date_range
                    }
                    if date_filter_info_to_pass['no_results_in_date_range']:
                        logger.warning(f"⚠️ NO RESULTS IN DATE RANGE: {date_filter_info_to_pass['date_filter_requested']}")
                
                # Generate conversational response using LLM with full context
                response_text, patent_ids, patent_titles = await generate_conversational_response(
                    query=query,
                    conversation_history=conversation_history,
                    search_results=search_results if search_results else None,
                    search_type=source,
                    user_context=user_context,
                    date_filter_info=date_filter_info_to_pass
                )
            
            # Validate response was generated
            if not response_text or not response_text.strip():
                logger.error(f"❌ Empty response generated for query: {query[:50]}...")
                logger.error(f"   Source: {source}, Search results count: {len(search_results) if search_results else 0}")
                response_text = "I apologize, but I encountered an issue generating a response. Please try rephrasing your question or try again later."

        logger.info(f"📨 Completed processing with source: {source}, Response length: {len(response_text) if response_text else 0} characters")

        # Save conversation turn to database
        context_used = len(conversation_history) > 0

        # Get usage data from the conversational response function
        usage_data = {}
        if hasattr(generate_conversational_response, '_last_usage'):
            usage_data = generate_conversational_response._last_usage
        elif hasattr(web_search, '_last_usage'):
            usage_data = web_search._last_usage

        return ChatResponse(
            response=response_text,
            source=source,
            context_used=context_used,
            conversation_id=conversation_id,
            context={"message_count": len(conversation_history)} if conversation_history else None,
            usage=usage_data if usage_data else None,
            patent_ids=patent_ids if 'patent_ids' in locals() else [],
            patent_titles=patent_titles if 'patent_titles' in locals() else []
        )

    except Exception as e:
        logger.error(f"Error processing chat query: {e}")
        return ChatResponse(
            response="I apologize, but I encountered an error processing your request. Please try again.",
            source="error",
            context_used=False,
            conversation_id=conversation_id,
            patent_ids=[],
            patent_titles=[]
        )