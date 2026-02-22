# ScienceBridge ChromaDB Shared Module

A unified, cross-language interface for ChromaDB operations across different ScienceBridge projects.

## Features

- **Multi-language Support**: Python, JavaScript, and TypeScript clients
- **Flexible Configuration**: Environment variables and programmatic configuration
- **Connection Management**: Automatic client lifecycle management
- **Error Handling**: Comprehensive error handling with custom exceptions
- **Collection Caching**: Efficient collection management
- **High-level Operations**: Simplified CRUD operations for documents

## Quick Start

### Python Usage

```python
from shared.chromadb import ChromaDBManager, ChromaDBOperations

# Initialize manager
manager = ChromaDBManager()

# Use operations
ops = ChromaDBOperations(manager)

# Add documents
ops.add_documents(
    collection_name="my_collection",
    documents=["Document 1", "Document 2"],
    metadatas=[{"source": "web"}, {"source": "api"}]
)

# Search documents
results = ops.similarity_search("my_collection", "query text", n_results=5)
```

### JavaScript/TypeScript Usage

```javascript
import { ChromaDBManager, getCollection } from './shared/chromadb/js/client';

// Initialize manager
const manager = new ChromaDBManager();

// Get collection
const collection = await manager.getCollection('my_collection');

// Or use convenience function
const collection = await getCollection('my_collection');
```

## Configuration

### Environment Variables

```bash
# ChromaDB Connection
CHROMADB_HOST=localhost
CHROMADB_PORT=8000
CHROMADB_PATH=./data
CHROMADB_AUTH_TOKEN=your_token_here
CHROMADB_SSL=false
CHROMADB_TIMEOUT=30
CHROMADB_MAX_RETRIES=3
```

### Programmatic Configuration

```python
from shared.chromadb import ChromaDBConfig, ChromaDBManager

config = ChromaDBConfig(
    host="remote-server.com",
    port=8000,
    auth_token="your_token",
    ssl=True
)

manager = ChromaDBManager(config)
```

## API Reference

### ChromaDBManager

Main class for managing ChromaDB connections and collections.

#### Methods

- `get_collection(name, metadata)`: Get or create a collection
- `list_collections()`: List all collections
- `delete_collection(name)`: Delete a collection
- `reset_database()`: Reset the entire database
- `close()`: Close client connection

### ChromaDBOperations

High-level operations for document management.

#### Methods

- `add_documents(collection_name, documents, metadatas, ids, embeddings)`: Add documents
- `query_documents(collection_name, query_texts, n_results, where)`: Query documents
- `update_documents(collection_name, ids, documents, metadatas, embeddings)`: Update documents
- `delete_documents(collection_name, ids, where)`: Delete documents
- `similarity_search(collection_name, query_text, n_results, where)`: Semantic search

## Project Structure

```
shared/chromadb/
├── __init__.py          # Main module exports
├── config.py            # Configuration management
├── client.py            # Core client functionality
├── operations.py        # High-level operations
├── exceptions.py        # Custom exceptions
├── requirements.txt     # Python dependencies
├── js/                  # JavaScript/TypeScript client
│   ├── client.js       # JavaScript client
│   ├── client.ts       # TypeScript client
│   └── package.json    # Node.js package
└── README.md           # This file
```

## Installation

### Python

```bash
cd shared/chromadb
pip install -r requirements.txt
```

### JavaScript/TypeScript

```bash
cd shared/chromadb/js
npm install
npm run build
```

## Usage Examples

### Basic Document Management

```python
from shared.chromadb import ChromaDBManager, ChromaDBOperations

manager = ChromaDBManager()
ops = ChromaDBOperations(manager)

# Create a collection and add documents
collection_name = "research_papers"
documents = [
    "Machine learning applications in healthcare",
    "Quantum computing advances in cryptography",
    "Climate change impact on biodiversity"
]

metadatas = [
    {"category": "healthcare", "year": 2023},
    {"category": "computing", "year": 2023},
    {"category": "environment", "year": 2023}
]

# Add documents
ops.add_documents(collection_name, documents, metadatas)

# Search for related documents
results = ops.similarity_search(collection_name, "machine learning", n_results=3)
```

### Advanced Querying

```python
# Query with metadata filters
results = ops.query_documents(
    collection_name="research_papers",
    query_texts=["artificial intelligence"],
    n_results=10,
    where={"category": "computing", "year": 2023}
)

# Update document metadata
ops.update_documents(
    collection_name="research_papers",
    ids=["doc_id_1"],
    metadatas=[{"category": "AI", "year": 2024}]
)
```

## Error Handling

The module provides custom exceptions for different error types:

```python
from shared.chromadb import (
    ChromaDBError,
    ChromaDBConnectionError,
    ChromaDBCollectionError,
    ChromaDBQueryError
)

try:
    results = ops.similarity_search("my_collection", "query")
except ChromaDBConnectionError as e:
    print(f"Connection failed: {e}")
except ChromaDBQueryError as e:
    print(f"Query failed: {e}")
```

## Contributing

When adding new features:

1. Update both Python and JavaScript/TypeScript implementations
2. Add proper error handling
3. Include comprehensive tests
4. Update documentation
5. Follow the existing code style

## License

MIT License - see LICENSE file for details.
