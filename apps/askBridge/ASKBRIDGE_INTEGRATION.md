# AskBridge Integration

This document describes the integration between the ScienceBridge Node.js API and the AskBridge Python service.

## Overview

The Node.js API acts as a proxy server that:
1. **Authenticates users** using JWT tokens
2. **Extracts user context** (name, role, location, preferences) from the database
3. **Forwards requests** to the AskBridge service
4. **Returns responses** to the client

## Architecture

```
Client (Frontend) 
    ↓ HTTP Request with JWT
Node.js API (ScienceBridge)
    ↓ Authenticate & Extract User Context
    ↓ Forward to AskBridge
AskBridge Python Service
    ↓ Process with User Context
    ↓ Return Response
Node.js API (ScienceBridge)
    ↓ Return to Client
Client (Frontend)
```

## API Endpoints

### 1. Synchronous Chat
```
POST /api/askbridge/chat
Authorization: Bearer <jwt_token>
Content-Type: application/json

{
  "query": "Show me patents about cancer treatment",
  "conversation_id": "optional_conversation_id"
}
```

**Response:**
```json
{
  "success": true,
  "data": {
    "response": "Here are some patents related to cancer treatment...",
    "source": "patent_search",
    "context_used": true,
    "conversation_id": "conv_123456",
    "metadata": {}
  }
}
```

### 2. Streaming Chat
```
POST /api/askbridge/chat/stream
Authorization: Bearer <jwt_token>
Content-Type: application/json

{
  "query": "Tell me about AI in healthcare",
  "conversation_id": "optional_conversation_id"
}
```

**Response:** Server-Sent Events (SSE) stream

### 3. Health Check
```
GET /api/askbridge/health
```

**Response:**
```json
{
  "success": true,
  "data": {
    "askbridge_status": "healthy",
    "response_time": "150ms",
    "version": "1.0.0"
  }
}
```

### 4. Conversation History
```
GET /api/askbridge/conversation/:conversation_id
Authorization: Bearer <jwt_token>
```

**Response:**
```json
{
  "success": true,
  "data": {
    "conversation_id": "conv_123456",
    "message_count": 5,
    "messages": [
      {
        "id": "msg_1",
        "role": "user",
        "content": "Show me patents about cancer",
        "timestamp": "2024-01-01T10:00:00Z",
        "metadata": {}
      },
      {
        "id": "msg_2", 
        "role": "assistant",
        "content": "Here are some patents related to cancer...",
        "timestamp": "2024-01-01T10:00:05Z",
        "metadata": {"source": "patent_search"}
      }
    ]
  }
}
```

### 5. User Conversations List
```
GET /api/askbridge/conversations?limit=20&offset=0
Authorization: Bearer <jwt_token>
```

**Response:**
```json
{
  "success": true,
  "data": {
    "user_id": "user_123",
    "conversation_count": 3,
    "conversations": [
      {
        "id": "conv_123456",
        "title": "Cancer Research Discussion",
        "created_at": "2024-01-01T10:00:00Z",
        "updated_at": "2024-01-01T10:30:00Z",
        "message_count": 5,
        "metadata": {}
      }
    ]
  }
}
```

### 6. Filter Analysis
```
POST /api/askbridge/filters/analyze
Authorization: Bearer <jwt_token>
Content-Type: application/json

{
  "query": "Show me cancer research patents"
}
```

**Response:**
```json
{
  "success": true,
  "data": {
    "success": true,
    "filters": {
      "Main Sector": ["Life Sciences"],
      "Primary Therapeutic Area": ["Oncology"],
      "Therapeutic Modalities": ["Biologics", "Cell Therapy"]
    }
  }
}
```

### 7. Filter Categories
```
GET /api/askbridge/filters/categories
```

**Response:**
```json
{
  "success": true,
  "data": {
    "success": true,
    "categories": {
      "Main Sector": ["Life Sciences", "Medical Devices"],
      "Primary Therapeutic Area": ["Oncology", "Cardiovascular", "Neurology"],
      "Therapeutic Modalities": ["Biologics", "Cell Therapy", "Gene Therapy"]
    },
    "total_categories": 15,
    "total_filters": 150
  }
}
```

### 8. Filter Search
```
GET /api/askbridge/filters/search?query=cancer&category=Primary Therapeutic Area&limit=10
```

**Response:**
```json
{
  "success": true,
  "data": {
    "success": true,
    "query": "cancer",
    "category": "Primary Therapeutic Area",
    "results": [
      {
        "category": "Primary Therapeutic Area",
        "value": "Oncology",
        "match_score": 0.9
      }
    ],
    "total_found": 1
  }
}
```

### 9. Popular Filters
```
GET /api/askbridge/filters/popular?limit=10
```

**Response:**
```json
{
  "success": true,
  "data": {
    "success": true,
    "popular_filters": [
      {
        "category": "Main Sector",
        "value": "Life Sciences",
        "usage_count": 150
      }
    ],
    "total_returned": 10
  }
}
```

### 10. Admin - Conversation Statistics
```
GET /api/askbridge/admin/conversation-stats?days=30
Authorization: Bearer <admin_jwt_token>
```

**Response:**
```json
{
  "success": true,
  "data": {
    "period_days": 30,
    "total_conversations": 150,
    "active_conversations": 45,
    "total_messages": 1200,
    "user_messages": 600,
    "assistant_messages": 600,
    "daily_conversations": [...]
  }
}
```

### 11. Admin - Token Usage Statistics
```
GET /api/askbridge/admin/token-usage?days=30
Authorization: Bearer <admin_jwt_token>
```

**Response:**
```json
{
  "success": true,
  "data": {
    "period_days": 30,
    "total_prompt_tokens": 50000,
    "total_completion_tokens": 25000,
    "total_tokens": 75000,
    "total_cost": 0.15,
    "message_count": 600,
    "average_tokens_per_message": 125,
    "daily_usage": [...],
    "top_users": [...]
  }
}
```

### 12. Admin - System Health
```
GET /api/askbridge/admin/system-health
Authorization: Bearer <admin_jwt_token>
```

**Response:**
```json
{
  "success": true,
  "data": {
    "timestamp": "2024-01-01T10:00:00Z",
    "recent_activity": {
      "conversations_last_hour": 5,
      "messages_last_hour": 25
    },
    "database": {
      "collections": 3,
      "data_size_mb": 125.5,
      "storage_size_mb": 200.0
    }
  }
}
```

### 13. Admin - Dashboard
```
GET /api/askbridge/admin/dashboard?days=30
Authorization: Bearer <admin_jwt_token>
```

**Response:**
```json
{
  "success": true,
  "data": {
    "conversation_stats": {...},
    "token_usage": {...},
    "system_health": {...},
    "generated_at": "2024-01-01T10:00:00Z"
  }
}
```

### 14. Admin - User Statistics
```
GET /api/askbridge/admin/user/{user_id}/stats?days=30
Authorization: Bearer <admin_jwt_token>
```

**Response:**
```json
{
  "success": true,
  "data": {
    "user_id": "user_123",
    "period_days": 30,
    "conversations": 5,
    "messages": 25,
    "total_tokens": 3000,
    "total_cost": 0.006,
    "average_tokens_per_message": 120
  }
}
```

### 15. Admin - Summary
```
GET /api/askbridge/admin/summary
Authorization: Bearer <admin_jwt_token>
```

**Response:**
```json
{
  "success": true,
  "data": {
    "period": "Last 7 days",
    "conversations": {
      "total": 25,
      "active": 8,
      "messages": 150
    },
    "tokens": {
      "total": 15000,
      "cost": 0.03,
      "average_per_message": 100
    },
    "system": {
      "recent_conversations": 2,
      "recent_messages": 10,
      "database_size_mb": 125.5
    }
  }
}
```

## Configuration

### Environment Variables

Add these to your `.env` file:

```env
# AskBridge Service Configuration
ASKBRIDGE_BASE_URL=http://localhost:8001
ASKBRIDGE_TIMEOUT=30000
ASKBRIDGE_RETRY_ATTEMPTS=3
ASKBRIDGE_RETRY_DELAY=1000
```

### User Context Mapping

The system automatically maps user data to AskBridge context:

| User Field | AskBridge Context | Description |
|------------|------------------|-------------|
| `name` | `user_context.name` | User's full name |
| `role` | `user_context.role` | User role (researcher, investor, etc.) |
| `location` | `user_context.location` | User's location |
| `preferences` | `user_context.preferences` | User's interests/preferences |

## Features

### 1. Authentication
- All endpoints require JWT authentication
- User context is automatically extracted from the database
- No need to pass user details in the request body
- Admin-only endpoints for sensitive operations

### 2. Error Handling
- Retry logic for failed requests
- Proper error messages and status codes
- AskBridge service health monitoring
- Comprehensive error logging

### 3. User Personalization
- Automatic role-based personalization
- User preferences and location context
- Personalized greetings and responses
- Role-specific response adaptation

### 4. Conversation Management
- Conversation ID tracking
- Context preservation across messages
- Follow-up question support
- Conversation history retrieval

### 5. Filter System
- Intelligent query analysis for filter extraction
- Comprehensive filter categories and subcategories
- Filter search and discovery
- Popular filters tracking
- 15+ filter categories with 150+ total filters

### 6. Admin Dashboard
- Real-time conversation statistics
- OpenAI token usage tracking and cost analysis
- User activity monitoring
- System health metrics
- Database performance monitoring
- Comprehensive admin dashboard

### 7. Analytics & Monitoring
- Token usage tracking per user and conversation
- Cost analysis and budgeting
- Usage patterns and trends
- Top users by activity
- Daily/weekly/monthly statistics

## Usage Examples

### Frontend Integration

```javascript
// Send a chat message
const response = await fetch('/api/askbridge/chat', {
  method: 'POST',
  headers: {
    'Authorization': `Bearer ${token}`,
    'Content-Type': 'application/json'
  },
  body: JSON.stringify({
    query: 'Show me patents about cancer treatment'
  })
});

const data = await response.json();
console.log(data.data.response);

// Get conversation history
const historyResponse = await fetch(`/api/askbridge/conversation/${conversationId}`, {
  headers: {
    'Authorization': `Bearer ${token}`
  }
});

const historyData = await historyResponse.json();
console.log(historyData.data.messages);

// Get user's conversations list
const conversationsResponse = await fetch('/api/askbridge/conversations?limit=10&offset=0', {
  headers: {
    'Authorization': `Bearer ${token}`
  }
});

const conversationsData = await conversationsResponse.json();
console.log(conversationsData.data.conversations);

// Analyze query for filters
const filterResponse = await fetch('/api/askbridge/filters/analyze', {
  method: 'POST',
  headers: {
    'Authorization': `Bearer ${token}`,
    'Content-Type': 'application/json'
  },
  body: JSON.stringify({
    query: 'Show me cancer research patents'
  })
});

const filterData = await filterResponse.json();
console.log(filterData.data.filters);

// Get filter categories
const categoriesResponse = await fetch('/api/askbridge/filters/categories');
const categoriesData = await categoriesResponse.json();
console.log(categoriesData.data.categories);

// Search filters
const searchResponse = await fetch('/api/askbridge/filters/search?query=cancer&limit=10');
const searchData = await searchResponse.json();
console.log(searchData.data.results);

// Get popular filters
const popularResponse = await fetch('/api/askbridge/filters/popular?limit=10');
const popularData = await popularResponse.json();
console.log(popularData.data.popular_filters);

// Admin: Get conversation statistics
const statsResponse = await fetch('/api/askbridge/admin/conversation-stats?days=30', {
  headers: {
    'Authorization': `Bearer ${adminToken}`
  }
});
const statsData = await statsResponse.json();
console.log(statsData.data);

// Admin: Get token usage
const tokenResponse = await fetch('/api/askbridge/admin/token-usage?days=30', {
  headers: {
    'Authorization': `Bearer ${adminToken}`
  }
});
const tokenData = await tokenResponse.json();
console.log(tokenData.data);

// Admin: Get system health
const healthResponse = await fetch('/api/askbridge/admin/system-health', {
  headers: {
    'Authorization': `Bearer ${adminToken}`
  }
});
const healthData = await healthResponse.json();
console.log(healthData.data);

// Admin: Get dashboard
const dashboardResponse = await fetch('/api/askbridge/admin/dashboard?days=30', {
  headers: {
    'Authorization': `Bearer ${adminToken}`
  }
});
const dashboardData = await dashboardResponse.json();
console.log(dashboardData.data);
```

### Streaming Chat

```javascript
// Stream chat response
const response = await fetch('/api/askbridge/chat/stream', {
  method: 'POST',
  headers: {
    'Authorization': `Bearer ${token}`,
    'Content-Type': 'application/json'
  },
  body: JSON.stringify({
    query: 'Tell me about AI in healthcare'
  })
});

const reader = response.body.getReader();
const decoder = new TextDecoder();

while (true) {
  const { done, value } = await reader.read();
  if (done) break;
  
  const chunk = decoder.decode(value);
  console.log(chunk);
}
```

## Filter Categories

The system includes comprehensive filter categories for life sciences and medical devices:

### Main Categories
- **Main Sector**: Life Sciences, Medical Devices
- **Primary Therapeutic Area**: 20+ areas including Oncology, Cardiovascular, Neurology, etc.
- **Therapeutic Modalities**: Biologics, Cell Therapy, Gene Therapy, Immunotherapies, etc.
- **Development Stage**: Preclinical, Phase I/II/III, Approved, Market
- **Technology Readiness Level**: TRL 1-9 levels
- **Intellectual Property Status**: Patent Pending, Patented, Trade Secret, etc.
- **Geographic Region**: North America, Europe, Asia-Pacific, etc.
- **Time Period**: Last 6 months, Last year, Custom date ranges

### Subcategories
- **Oncology Subcategories**: 11 specific cancer types
- **Biologics Subcategories**: 8 specific biologic types
- **Cell Therapy Subcategories**: 5 specific cell therapy types
- **Gene Therapy Subcategories**: 3 specific gene therapy types
- **Immunotherapies Subcategories**: 5 specific immunotherapy types
- **RNA Therapies Subcategories**: 4 specific RNA therapy types
- **Regenerative Medicine Subcategories**: 5 specific regenerative medicine types

## Admin Features

### Token Usage Tracking
- Real-time OpenAI token consumption monitoring
- Cost analysis and budgeting
- Per-user and per-conversation token tracking
- Daily, weekly, and monthly usage reports
- Top users by token consumption

### Conversation Analytics
- Total conversations and messages
- Active vs inactive conversations
- User engagement metrics
- Daily conversation trends
- Message distribution analysis

### System Health Monitoring
- Database performance metrics
- Recent activity indicators
- Storage usage tracking
- Service availability status
- Error rate monitoring

### User Management
- Individual user statistics
- User activity patterns
- Token usage per user
- Conversation history per user
- Performance metrics per user

## Testing

### 1. Run the test scripts
```bash
cd apps/main

# Test basic functionality
node test-askbridge.js

# Test admin endpoints (requires admin token)
node test-askbridge-admin.js

# Test filter endpoints
node test-askbridge-filters.js
```

### 2. Manual testing with curl
```bash
# Health check
curl http://localhost:3000/api/askbridge/health

# Chat (replace with real JWT token)
curl -X POST http://localhost:3000/api/askbridge/chat \
  -H "Authorization: Bearer YOUR_JWT_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"query": "Hello, how are you?"}'

# Filter analysis
curl -X POST http://localhost:3000/api/askbridge/filters/analyze \
  -H "Authorization: Bearer YOUR_JWT_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"query": "Show me cancer research patents"}'

# Get filter categories
curl http://localhost:3000/api/askbridge/filters/categories

# Search filters
curl "http://localhost:3000/api/askbridge/filters/search?query=cancer&limit=10"

# Admin: Get conversation stats (requires admin token)
curl -H "Authorization: Bearer ADMIN_JWT_TOKEN" \
  "http://localhost:3000/api/askbridge/admin/conversation-stats?days=30"

# Admin: Get token usage
curl -H "Authorization: Bearer ADMIN_JWT_TOKEN" \
  "http://localhost:3000/api/askbridge/admin/token-usage?days=30"

# Admin: Get system health
curl -H "Authorization: Bearer ADMIN_JWT_TOKEN" \
  "http://localhost:3000/api/askbridge/admin/system-health"
```

## Error Codes

| Code | Description |
|------|-------------|
| 401 | Authentication required |
| 403 | Admin access required (for admin endpoints) |
| 400 | Invalid request (missing query, invalid parameters, etc.) |
| 404 | User not found, conversation not found |
| 503 | AskBridge service unavailable |
| 500 | Internal server error |

## Security Considerations

1. **JWT Authentication**: All requests must include valid JWT tokens
2. **User Context**: User data is extracted server-side, not from client input
3. **Input Validation**: Query validation and sanitization
4. **Rate Limiting**: Consider implementing rate limiting for production
5. **CORS**: Configure CORS appropriately for your frontend domain

## Monitoring

- Health check endpoint for service monitoring
- Error logging for debugging
- Response time tracking
- Retry attempt logging

## Summary

The AskBridge integration provides a comprehensive AI-powered chat system with:

### Core Features
- **15 API Endpoints** covering chat, filters, admin, and analytics
- **Role-Based Personalization** with 8 user roles and adaptive responses
- **Comprehensive Filter System** with 15+ categories and 150+ filters
- **Admin Dashboard** with real-time analytics and monitoring
- **Token Usage Tracking** with cost analysis and budgeting
- **Conversation Management** with history and context preservation

### Technical Capabilities
- **JWT Authentication** with automatic user context extraction
- **Streaming Chat** with real-time responses
- **Error Handling** with retry logic and comprehensive logging
- **MongoDB Integration** for conversation and analytics storage
- **OpenAI Integration** with token usage tracking
- **Proxy Architecture** for secure service communication

### Admin Capabilities
- **Real-time Statistics** for conversations, messages, and users
- **Token Usage Monitoring** with cost analysis and trends
- **System Health Metrics** with database and service monitoring
- **User Analytics** with individual user statistics and patterns
- **Comprehensive Dashboard** with all metrics in one view

## Future Enhancements

1. **Advanced Analytics**: Machine learning insights and predictive analytics
2. **Rate Limiting**: Per-user rate limiting and usage quotas
3. **Caching**: Response caching for common queries and filters
4. **Webhooks**: Real-time notifications and event streaming
5. **API Versioning**: Version management for backward compatibility
6. **Advanced Filtering**: AI-powered filter suggestions and recommendations
7. **Export Features**: Data export for analytics and reporting
8. **Multi-language Support**: Internationalization for global users
