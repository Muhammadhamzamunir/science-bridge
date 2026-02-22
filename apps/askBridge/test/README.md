# IP Chat Application

An interactive chat application that combines ChromaDB IP database search with OpenAI for intelligent conversations about intellectual property technologies.

## 🚀 Features

- **IP Database Search**: Natural language search through university IP database
- **Enhanced Patent Information**: Detailed patent details including title, university, sector, therapeutic area, market applications, and technology summaries
- **OpenAI Integration**: Chat with AI about search results and get insights
- **Interactive Interface**: User-friendly command-line interface
- **Context Awareness**: Maintains conversation history for better AI responses
- **Patent Conversations**: Ask specific questions about patents and get intelligent analysis

## 📋 Prerequisites

1. **ChromaDB Setup**: Ensure the shared ChromaDB module is working with data
2. **OpenAI API Key**: Get an API key from [OpenAI](https://platform.openai.com/)
3. **Python Environment**: Python 3.8+ with required packages

## 🛠️ Setup

### 1. Install Dependencies

```bash
cd apps/askBridge/test
pip install -r requirements.txt
```

### 2. Set Environment Variables

The app automatically loads environment variables from:
- `shared/chromadb/.env` - MongoDB connection and ChromaDB settings
- `../.env` - OpenAI API key

Make sure your OpenAI API key is set in `../.env`:
```bash
OPEN_AI_API=your_openai_api_key_here
```

## 🎯 Usage

### Basic Search and Chat

```bash
python ip_chat_app.py
```

**Commands:**
- `search <query>` - Search for patents (e.g., "search machine learning cancer treatment")
- `quit` - Exit the application

**Example Workflow:**
1. Start the app: `python ip_chat_app.py`
2. Search for patents: `search lipid nanoparticles pharmaceutical`
3. Ask questions about the results: "What are the key advantages of this technology?"
4. Continue the conversation: "How could this be commercialized?"

### What You Can Ask About Patents

Once you have search results, you can ask questions like:

- **Technology Analysis**: "What are the key advantages of this technology?"
- **Commercialization**: "How could this be commercialized?"
- **Market Applications**: "What are the potential market applications?"
- **Competitive Analysis**: "How does this compare to existing solutions?"
- **Technical Challenges**: "What are the technical challenges?"
- **Licensing**: "Who would be interested in licensing this?"
- **Development**: "What are the next steps for development?"
- **Regulatory**: "What regulatory approvals might be needed?"

### Example Conversation

```
💬 You: search cancer immunotherapy treatment
🔍 Found 3 relevant patents...

💬 You: What are the key advantages of the first patent?
🤖 AI: Based on the patent information, this technology offers several key advantages...

💬 You: How could this be commercialized?
🤖 AI: This technology has strong commercialization potential through several pathways...
```

## 🧪 Testing

### Test Setup
```bash
python test_setup.py
```

### Test Demo
```bash
python demo.py
```

### Test Conversation
```bash
python test_conversation.py
```

## 📊 Patent Information Available

Each patent search result includes:

- **Basic Details**: Title, University, Sector, Relevance Score
- **Technology Information**: Summary, Therapeutic Area, Market Applications
- **Content Preview**: Full patent content for context
- **Metadata**: Additional fields like processing timestamp, chunk information

## 🔍 Search Capabilities

- **Natural Language**: Use conversational queries like "machine learning for medical diagnosis"
- **Technical Terms**: Search for specific technologies like "CRISPR gene editing"
- **Industry Focus**: Find patents in specific sectors like "renewable energy" or "biotechnology"
- **University Research**: Discover innovations from specific universities

## 🤖 AI Conversation Features

- **Context Awareness**: AI remembers the patents you're discussing
- **Intelligent Analysis**: Get insights about technology, market potential, and applications
- **Conversation History**: Maintains context across multiple questions
- **Expert Knowledge**: AI acts as an IP analyst and technology consultant

## 🚀 Advanced Usage

### Custom Searches
- Combine multiple concepts: "AI machine learning medical imaging"
- Focus on specific areas: "nanotechnology drug delivery cancer"
- University-specific: "Stanford University biotechnology"

### Deep Analysis
- Ask for comparisons between patents
- Request market analysis and competitive landscape
- Get technical feasibility assessments
- Explore licensing and partnership opportunities

## 📁 File Structure

```
apps/askBridge/test/
├── ip_chat_app.py          # Main interactive chat application
├── demo.py                  # Demo script showing capabilities
├── test_setup.py           # Setup verification script
├── test_conversation.py    # Conversation testing script
├── load_env.py             # Environment variable loader
├── requirements.txt        # Python dependencies
└── README.md              # This file
```

## 🔧 Troubleshooting

### Common Issues

1. **No search results**: Ensure ChromaDB has data and environment variables are loaded
2. **OpenAI errors**: Check API key and internet connection
3. **Import errors**: Verify the shared ChromaDB module path

### Debug Commands

```bash
# Test environment loading
python load_env.py

# Test ChromaDB connection
python test_setup.py

# Debug collection contents
python debug_collection.py
```

## 🎉 What's New

This enhanced version provides:
- **Detailed patent information** instead of just basic metadata
- **Rich context** for AI conversations about patents
- **Better search results** with content previews
- **Intelligent patent analysis** through OpenAI integration
- **Conversational interface** for exploring patent technologies

## 📞 Support

This application is part of the ScienceBridge project. For issues or questions, check the main project documentation or contact the development team.

---

**Ready to explore patents?** Run `python ip_chat_app.py` and start discovering innovative technologies! 🚀
