# ScienceBridge Chat API Documentation

A powerful REST API for intelligent patent and research search with conversation management and file processing capabilities.

## Overview

The ScienceBridge Chat API provides:
- 🤖 **Intelligent Chat**: Context-aware responses using RAG (patent database) and web search
- 📄 **File Upload**: Support for .txt, .pdf, .doc, .docx files  
- 🔍 **Filter Analysis**: Extract structured search filters from natural language queries
- 💬 **Conversation Management**: Persistent chat history with MongoDB storage
- 🎯 **Smart Routing**: Automatic decision-making between RAG, web search, or combined approaches

## Base URL

```
http://localhost:8001
```

## Authentication

Currently no authentication required. All endpoints expect a `user_id` parameter for conversation management.

---

## Chat API

### 1. Streaming Chat (Recommended)

**Endpoint:** `POST /chat`

Real-time streaming responses with optional file upload support.

#### Request Methods

**Method 1: Form Data (with optional file)**
```bash
curl -X POST "http://localhost:8001/chat" \
  -F "query=Tell me about cancer immunotherapy patents" \
  -F "user_id=user123" \
  -F "conversation_id=optional_conversation_id" \
  -F "file=@document.pdf"
```

**Method 2: Form Data (text only)**
```bash
curl -X POST "http://localhost:8001/chat" \
  -F "query=Show me AI in drug discovery patents" \
  -F "user_id=user123"
```

#### Request Parameters

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `query` | string | Yes | User's question or search query |
| `user_id` | string | Yes | Unique identifier for the user |
| `conversation_id` | string | No | Existing conversation ID (auto-created if not provided) |
| `file` | file | No | Document file (.txt, .pdf, .doc, .docx) |

#### Response Format

Streaming Server-Sent Events (SSE) with JSON payloads:

```javascript
// Status updates
data: {"type": "status", "message": "Processing your query...", "status": "thinking"}
data: {"type": "status", "message": "Searching patent database...", "status": "searching"}

// Source information  
data: {"type": "source", "source": "rag", "context": true}

// Response content (streamed in chunks)
data: {"type": "content", "chunk": "Based on our patent database, here are"}
data: {"type": "content", "chunk": " relevant cancer immunotherapy patents:"}

// Completion
data: {"type": "complete", "message": "Response completed"}

// Error (if any)
data: {"type": "error", "error": "Error message", "message": "User-friendly error"}
```

#### Response Types

- **`status`**: Processing updates (`thinking`, `searching`, `file_processing`, `analysis`)
- **`source`**: Information source (`rag`, `web`, `combined`, `general`)
- **`content`**: Response text chunks
- **`complete`**: Response finished successfully
- **`error`**: Error occurred during processing

---

### 2. Synchronous Chat

**Endpoint:** `POST /chat/sync`

Non-streaming endpoint for simple request-response patterns.

#### Request Methods

**Method 1: JSON**
```bash
curl -X POST "http://localhost:8001/chat/sync" \
  -H "Content-Type: application/json" \
  -d '{
    "query": "Find patents about CRISPR gene editing",
    "user_id": "user123",
    "conversation_id": "optional_conversation_id"
  }'
```

**Method 2: Form Data with File**
```bash
curl -X POST "http://localhost:8001/chat/sync" \
  -F "query=Analyze this research paper" \
  -F "user_id=user123" \
  -F "file=@research_paper.pdf"
```

#### Response Format

```json
{
  "success": true,
  "response": "Here are the CRISPR gene editing patents from our database...",
  "source": "rag",
  "conversation_id": "conv_12345",
  "context": {
    "query": "Find patents about CRISPR gene editing",
    "decision": "rag_search"
  },
  "file_info": {
    "filename": "research_paper.pdf",
    "file_size": 2048576,
    "word_count": 5432,
    "success": true
  }
}
```

#### Error Response

```json
{
  "success": false,
  "response": "I apologize, but I encountered an error processing your request.",
  "source": "error",
  "error": "Detailed error message"
}
```

---

## Filter Analysis API

Extract structured search filters from natural language queries for advanced filtering.

### Analyze Query for Filters

**Endpoint:** `POST /analyze-filters`

#### Request

```bash
curl -X POST "http://localhost:8001/analyze-filters" \
  -H "Content-Type: application/json" \
  -d '{
    "query": "Show me breast cancer immunotherapy patents from biotech companies filed in 2023"
  }'
```

#### Request Body

```json
{
  "query": "string"
}
```

#### Response

```json
{
  "success": true,
  "filters": {
    "Main Sector": ["Life Sciences"],
    "Primary Therapeutic Area": ["Oncology"],
    "Oncology Subcategories": ["Breast Cancer"],
    "Therapeutic Modalities": ["Immunotherapies"],
    "Developer Type": ["Biotech Company"],
    "Time Period": ["01/01/2023-31/12/2023"]
  }
}
```

#### Available Filter Categories

The API supports comprehensive filtering across:

- **Main Sector**: Life Sciences, Medical Devices
- **Therapeutic Areas**: Oncology, Cardiovascular, Neurology, etc.
- **Therapeutic Modalities**: Biologics, Cell Therapy, Gene Therapy, etc.
- **Development Phase**: Discovery, Preclinical, IND Preparation, etc.
- **Methodologies**: AI & Computational Platforms, Diagnostics, etc.
- **Developer Type**: Academic University, Biotech Company, Pharma Company, etc.
- **IP Status**: Active, Pending, Granted, etc.
- **Geographic Regions**: United States, EU5, China, Japan, etc.
- **Time Period**: Date ranges in DD/MM/YYYY format

---

## Conversation Management

### Get User Conversations

**Endpoint:** `GET /conversations/{user_id}`

```bash
curl "http://localhost:8001/conversations/user123?limit=10&offset=0"
```

#### Response
```json
{
  "success": true,
  "data": [
    {
      "id": "conv_123",
      "user_id": "user123", 
      "title": "Cancer immunotherapy discussion",
      "summary": "Discussion about patents...",
      "created_at": "2024-01-01T10:00:00Z",
      "updated_at": "2024-01-01T10:30:00Z"
    }
  ],
  "pagination": {
    "limit": 10,
    "offset": 0,
    "total": 1
  }
}
```

### Get Conversation Messages

**Endpoint:** `GET /conversations/{conversation_id}/messages/{user_id}`

```bash
curl "http://localhost:8001/conversations/conv_123/messages/user123?limit=50"
```

### Update Conversation

**Endpoint:** `PUT /conversations/{conversation_id}`

```bash
curl -X PUT "http://localhost:8001/conversations/conv_123" \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "user123",
    "title": "Updated title",
    "summary": "Updated summary"
  }'
```

### Archive Conversation

**Endpoint:** `DELETE /conversations/{conversation_id}?user_id=user123`

```bash
curl -X DELETE "http://localhost:8001/conversations/conv_123?user_id=user123"
```

---

## File Upload Support

### Supported File Types
- **Text**: `.txt`
- **PDF**: `.pdf`  
- **Word**: `.doc`, `.docx`

### File Processing
1. Text extraction from uploaded documents
2. Content analysis and integration with user query
3. Combined query processing through intelligent routing
4. File metadata storage in conversation history

### File Upload Example

```bash
curl -X POST "http://localhost:8001/chat" \
  -F "query=Summarize the key findings from this research paper" \
  -F "user_id=researcher_001" \
  -F "file=@cancer_research_2024.pdf"
```

---

## Response Sources

The API intelligently routes queries and indicates the source:

| Source | Description |
|--------|-------------|
| `rag` | Patent database search using ChromaDB vector similarity |
| `web` | Current information using web search capabilities |  
| `combined` | Both patent database and web search results |
| `general` | General knowledge responses |
| `greeting` | Simple greeting responses |
| `error` | Error occurred during processing |

---

## Error Handling

### Common HTTP Status Codes

| Code | Description |
|------|-------------|
| `200` | Success |
| `400` | Bad Request (missing required parameters) |
| `500` | Internal Server Error |

### Error Response Format



```json
{
  "success": false,
  "response": "User-friendly error message",
  "source": "error",
  "error": "Technical error details"
}
```

---

## Rate Limiting

Currently no rate limiting implemented. Consider implementing appropriate limits for production use.

---

## Health Check

**Endpoint:** `GET /health`

```bash
curl "http://localhost:8001/health"
```

```json
{
  "status": "healthy",
  "service": "rag-web-chat-api",
  "timestamp": "2024-01-01T00:00:00Z"
}
```

---

## API Information

**Endpoint:** `GET /api`

```bash
curl "http://localhost:8001/api"
```

Returns comprehensive API information including available features and endpoints.

---

## Example Usage Scenarios

### 1. Simple Patent Search
```bash
curl -X POST "http://localhost:8001/chat/sync" \
  -H "Content-Type: application/json" \
  -d '{
    "query": "Show me AI patents in drug discovery",
    "user_id": "pharma_researcher_01"
  }'
```

### 2. Follow-up Question with Context
```bash
curl -X POST "http://localhost:8001/chat/sync" \
  -H "Content-Type: application/json" \
  -d '{
    "query": "Tell me more about the second patent",
    "user_id": "pharma_researcher_01", 
    "conversation_id": "conv_previous_search"
  }'
```

### 3. Document Analysis
```bash
curl -X POST "http://localhost:8001/chat" \
  -F "query=What are the key innovations in this patent document?" \
  -F "user_id=ip_analyst_05" \
  -F "file=@us_patent_12345678.pdf"
```

### 4. Filter Analysis for Advanced Search
```bash
curl -X POST "http://localhost:8001/analyze-filters" \
  -H "Content-Type: application/json" \
  -d '{
    "query": "Find CAR-T cell therapy patents from universities filed in the last 2 years"
  }'
```

---

## Best Practices

1. **Always include user_id** for proper conversation management
2. **Use streaming endpoint** (`/chat`) for better user experience
3. **Provide conversation_id** for follow-up questions to maintain context
4. **Handle file uploads** with form data, not JSON
5. **Parse SSE responses** properly for streaming endpoints
6. **Implement error handling** for both network and API errors
7. **Use filter analysis** to build advanced search interfaces

---

## Development & Testing

### Start the Server
```bash
cd /path/to/askBridge
python api/chat_endpoint.py
```

The API will be available at `http://localhost:8001`

### Test Endpoint
```bash
curl "http://localhost:8001/test"
```

Runs internal tests with sample queries to verify functionality.