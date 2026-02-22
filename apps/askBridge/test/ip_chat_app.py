#!/usr/bin/env python3
"""
Intelligent IP Chat Application
Unified chat interface that automatically searches and discusses IPs based on conversation
"""

import os
import sys
import logging
import asyncio
from typing import List, Dict, Any, Optional
from datetime import datetime

# Load environment variables first
from load_env import load_environment
load_environment()

# Add the shared chromadb module to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '../../../shared/chromadb'))

from client import ChromaDBManager
from operations import ChromaDBOperations
import openai

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

class IntelligentIPChatApp:
    """Intelligent chat application that automatically searches and discusses IPs"""
    
    def __init__(self):
        self.client_manager = ChromaDBManager()
        self.operations = ChromaDBOperations(self.client_manager)
        self.collection_name = 'technology_opportunities'
        self.conversation_history = []
        self.current_context = None
        
        # Initialize OpenAI client (new API)
        if not os.getenv('OPENAI_API_KEY'):
            raise ValueError("OpenAI API key not found. Please set OPENAI_API_KEY in your environment.")
        
        logger.info("🤖 Intelligent IP Chat App initialized successfully")
    
    def search_patents(self, query: str, n_results: int = 5) -> List[Dict[str, Any]]:
        """Search for patents using natural language query"""
        try:
            logger.info(f"🔍 Searching for: {query}")
            results = self.operations.similarity_search(
                collection_name=self.collection_name,
                query_text=query,
                n_results=n_results
            )
            
            if results:
                logger.info(f"✅ Found {len(results)} relevant patents")
                return results
            else:
                logger.warning("⚠️ No patents found for the query")
                return []
                
        except Exception as e:
            logger.error(f"❌ Search failed: {e}")
            return []
    
    def format_patent_summary(self, results: List[Dict[str, Any]]) -> str:
        """Format patent results for conversation context"""
        if not results:
            return "No relevant patents found for your query."
        
        summary = f"I found {len(results)} relevant patents:\n\n"
        
        for i, result in enumerate(results[:3], 1):  # Show top 3
            metadata = result.get('metadata', {})
            distance = result.get('distance', 0)
            
            ip_title = metadata.get('ip_title', 'Unknown Title')
            university = metadata.get('university', 'Unknown University')
            main_sector = metadata.get('main_sector', 'Unknown Sector')
            therapeutic_area = metadata.get('therapeutic_area', '')
            market_application = metadata.get('market_application', '')
            
            summary += f"**Patent {i}: {ip_title}**\n"
            summary += f"   University: {university}\n"
            summary += f"   Sector: {main_sector}\n"
            summary += f"   Relevance: {1 - distance:.3f}\n"
            
            if therapeutic_area:
                summary += f"   Therapeutic Area: {therapeutic_area}\n"
            if market_application:
                summary += f"   Market Application: {market_application[:100]}...\n"
            
            summary += "\n"
        
        return summary
    
    async def intelligent_chat(self, user_message: str) -> str:
        """Intelligent chat that automatically searches and discusses IPs"""
        try:
            # Determine if this is an IP-related query
            ip_keywords = [
                'patent', 'technology', 'innovation', 'research', 'university', 'invention',
                'ai', 'machine learning', 'cancer', 'treatment', 'medical', 'device',
                'biotechnology', 'nanotechnology', 'drug', 'therapy', 'diagnostic',
                'algorithm', 'software', 'hardware', 'material', 'energy', 'environmental'
            ]
            
            is_ip_query = any(keyword.lower() in user_message.lower() for keyword in ip_keywords)
            
            # Build the conversation context
            messages = [
                {"role": "system", "content": """You are an expert intellectual property analyst and technology consultant. 
You help users understand and discuss patents, technologies, and their applications.

When users ask about technologies, patents, or innovations, you should:
1. Automatically search for relevant patents in the database
2. Provide intelligent analysis and insights about the technologies
3. Answer questions about commercialization, market potential, and applications
4. Be conversational and helpful

You can search for patents by mentioning technologies, industries, or specific concepts."""}
            ]
            
            # Add conversation history for context
            for msg in self.conversation_history[-10:]:
                messages.append(msg)
            
            # If this seems like an IP query, search for relevant patents
            if is_ip_query or self.current_context:
                search_query = user_message
                if self.current_context:
                    # Use context from previous conversation
                    search_query = f"{self.current_context} {user_message}"
                
                # Search for patents
                search_results = self.search_patents(search_query, n_results=5)
                
                if search_results:
                    # Add patent information to the conversation
                    patent_summary = self.format_patent_summary(search_results)
                    self.current_context = search_query
                    
                    # Update system message with patent context
                    messages[0]["content"] += f"\n\nHere are relevant patents for our discussion:\n{patent_summary}"
                    
                    # Add user message
                    messages.append({"role": "user", "content": user_message})
                    
                    # Get AI response
                    client = openai.OpenAI(api_key=os.getenv('OPENAI_API_KEY'))
                    response = await asyncio.to_thread(
                        client.chat.completions.create,
                        model="gpt-3.5-turbo",
                        messages=messages,
                        max_tokens=800,
                        temperature=0.7
                    )
                    
                    ai_response = response.choices[0].message.content
                    
                else:
                    # No patents found, but still respond intelligently
                    messages.append({"role": "user", "content": user_message})
                    
                    client = openai.OpenAI(api_key=os.getenv('OPENAI_API_KEY'))
                    response = await asyncio.to_thread(
                        client.chat.completions.create,
                        model="gpt-3.5-turbo",
                        messages=messages,
                        max_tokens=600,
                        temperature=0.7
                    )
                    
                    ai_response = response.choices[0].message.content
                    ai_response += "\n\nNote: I couldn't find specific IP Technologies for your query, but I'm happy to discuss the general topic or help you refine your search."
            else:
                # General conversation
                messages.append({"role": "user", "content": user_message})
                
                client = openai.OpenAI(api_key=os.getenv('OPENAI_API_KEY'))
                response = await asyncio.to_thread(
                    client.chat.completions.create,
                    model="gpt-3.5-turbo",
                    messages=messages,
                    max_tokens=600,
                    temperature=0.7
                )
                
                ai_response = response.choices[0].message.content
            
            # Update conversation history
            self.conversation_history.append({"role": "user", "content": user_message})
            self.conversation_history.append({"role": "assistant", "content": ai_response})
            
            # Keep only last 20 messages to avoid token limits
            if len(self.conversation_history) > 20:
                self.conversation_history = self.conversation_history[-20:]
            
            return ai_response
            
        except Exception as e:
            logger.error(f"Intelligent chat failed: {e}")
            return f"Sorry, I encountered an error: {str(e)}"
    
    async def interactive_chat(self):
        """Main interactive chat loop"""
        print("\n🤖 Welcome to the Intelligent IP Chat App!")
        print("=" * 60)
        print("I'm your AI IP analyst and technology consultant.")
        print("Just chat naturally about technologies, patents, or innovations!")
        print("I'll automatically search for relevant patents and discuss them with you.")
        print("=" * 60)
        print("\n💡 Examples of what you can ask:")
        print("• 'Tell me about AI in healthcare'")
        print("• 'What are the latest cancer treatment technologies?'")
        print("• 'How is nanotechnology being used in medicine?'")
        print("• 'What innovations exist in renewable energy?'")
        print("• 'Tell me about machine learning patents'")
        print("=" * 60)
        
        while True:
            try:
                user_input = input("\n💬 You: ").strip()
                
                if user_input.lower() in ['quit', 'exit', 'q']:
                    print("👋 Goodbye! Thanks for using the Intelligent IP Chat App.")
                    break
                
                if not user_input:
                    continue
                
                # Get intelligent response
                print("\n🤖 AI: Thinking...")
                response = await self.intelligent_chat(user_input)
                print(f"\n🤖 AI: {response}")
                
            except KeyboardInterrupt:
                print("\n\n👋 Goodbye! Thanks for using the Intelligent IP Chat App.")
                break
            except Exception as e:
                logger.error(f"Chat error: {e}")
                print(f"❌ An error occurred: {str(e)}")

async def main():
    """Main function"""
    try:
        app = IntelligentIPChatApp()
        await app.interactive_chat()
    except Exception as e:
        logger.error(f"Application error: {e}")
        print(f"❌ Application failed to start: {str(e)}")

if __name__ == "__main__":
    asyncio.run(main())
