# ScienceBridge Docker Setup Guide

Complete guide for deploying ScienceBridge Backend services using Docker.

## 📋 Table of Contents

- [Overview](#overview)
- [Architecture](#architecture)
- [Prerequisites](#prerequisites)
- [Quick Start](#quick-start)
- [Detailed Setup](#detailed-setup)
- [Environment Configuration](#environment-configuration)
- [Running the ChromaDB Pipeline](#running-the-chromadb-pipeline)
- [Testing the APIs](#testing-the-apis)
- [Container Management](#container-management)
- [Exporting Images](#exporting-images)
- [Troubleshooting](#troubleshooting)

---

## 🎯 Overview

The ScienceBridge Backend consists of three main services:

1. **AskBridge API** - AI-powered RAG (Retrieval Augmented Generation) chat API with web search
2. **ChromaDB** - Vector database for embeddings and similarity search
3. **Redis** - Cache and message broker

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                     Docker Network                          │
│                  (sciencebridge-network)                    │
│                                                             │
│  ┌──────────────┐    ┌──────────────┐    ┌──────────────┐ │
│  │  AskBridge   │    │   ChromaDB   │    │    Redis     │ │
│  │     API      │◄───┤  (Vectors)   │    │   (Cache)    │ │
│  │  Port: 8001  │    │  Port: 8000  │    │              │ │
│  └──────────────┘    └──────────────┘    └──────────────┘ │
│         │                                                   │
└─────────┼───────────────────────────────────────────────────┘
          │
          ▼
    External Access
   (HTTP Requests)
```

## ✅ Prerequisites

- **Docker** installed (version 20.10+)
- **Ubuntu Server** or similar Linux distribution
- **MongoDB Atlas** account (or MongoDB instance)
- **OpenAI API Key**
- At least **4GB RAM** and **20GB disk space**

## 🚀 Quick Start

### 1. Clone the Repository

```bash
git clone <repository-url>
cd ScienceBridge_BE
```

### 2. Create Environment File

```bash
cat > .env << 'EOF'
OPENAI_API_KEY=your_openai_api_key_here
MONGODB_URI=your_mongodb_connection_string_here
MONGO_DB=test
CHROMA_HOST=chromadb
CHROMA_PORT=8000
WORKERS=1
EOF
```

### 3. Build the AskBridge Image

```bash
docker build -f apps/askBridge/Dockerfile -t sciencebridge/askbridge:latest .
```

### 4. Create Docker Network

```bash
docker network create sciencebridge-network
```

### 5. Run All Containers

```bash
# Start ChromaDB
docker run -d \
  --name chromadb \
  --network sciencebridge-network \
  -p 8000:8000 \
  -v chromadb_data:/chroma/chroma \
  -e IS_PERSISTENT=TRUE \
  chromadb/chroma:latest

# Start Redis
docker run -d \
  --name redis \
  --network sciencebridge-network \
  redis:7-alpine

# Start AskBridge API
docker run -d \
  --name askbridge-api \
  --network sciencebridge-network \
  -p 8001:8001 \
  --env-file .env \
  -e CHROMA_HOST=chromadb \
  -e CHROMA_PORT=8000 \
  -e PORT=8001 \
  sciencebridge/askbridge:latest
```

### 6. Verify All Containers are Running

```bash
docker ps
```

You should see all three containers with status "Up".

---

## 📝 Detailed Setup

### Building the AskBridge Image

The AskBridge Dockerfile is optimized with multi-stage builds for smaller image size:

```bash
docker build -f apps/askBridge/Dockerfile -t sciencebridge/askbridge:latest .
```

**Build options:**
- Add `--no-cache` to force rebuild: `docker build --no-cache ...`
- Tag with version: `docker build ... -t sciencebridge/askbridge:v1.0.0`

### Network Setup

Create an isolated Docker network for service communication:

```bash
docker network create sciencebridge-network
```

**Network benefits:**
- Services can communicate using container names as hostnames
- Isolated from other Docker containers
- Better security

### Running ChromaDB

ChromaDB stores vector embeddings for RAG functionality:

```bash
docker run -d \
  --name chromadb \
  --network sciencebridge-network \
  -p 8000:8000 \
  -v chromadb_data:/chroma/chroma \
  -e IS_PERSISTENT=TRUE \
  -e ANONYMIZED_TELEMETRY=FALSE \
  chromadb/chroma:latest
```

**Volume:** `chromadb_data` persists embeddings across container restarts.

### Running Redis

Redis provides caching and message broker functionality:

```bash
docker run -d \
  --name redis \
  --network sciencebridge-network \
  redis:7-alpine
```

**Note:** Redis port (6379) is not exposed externally for security.

### Running AskBridge API

The main application server:

```bash
docker run -d \
  --name askbridge-api \
  --network sciencebridge-network \
  -p 8001:8001 \
  --env-file .env \
  -e CHROMA_HOST=chromadb \
  -e CHROMA_PORT=8000 \
  -e PORT=8001 \
  sciencebridge/askbridge:latest
```

**Alternative:** Pass environment variables individually:

```bash
docker run -d \
  --name askbridge-api \
  --network sciencebridge-network \
  -p 8001:8001 \
  -e OPENAI_API_KEY="sk-..." \
  -e MONGODB_URI="mongodb+srv://..." \
  -e MONGO_DB="test" \
  -e CHROMA_HOST="chromadb" \
  -e CHROMA_PORT="8000" \
  -e PORT="8001" \
  sciencebridge/askbridge:latest
```

---

## 🔐 Environment Configuration

### Required Environment Variables

Create a `.env` file with the following variables:

```bash
# ================================================
# OpenAI Configuration
# ================================================
OPENAI_API_KEY=sk-proj-your-actual-openai-key-here

# ================================================
# MongoDB Configuration
# ================================================
MONGODB_URI=mongodb+srv://username:password@cluster.mongodb.net/?retryWrites=true&w=majority
MONGO_DB=test

# ================================================
# ChromaDB Configuration
# ================================================
CHROMA_HOST=chromadb
CHROMA_PORT=8000
CHROMA_ANONYMIZED_TELEMETRY=FALSE

# ================================================
# Service Configuration
# ================================================
WORKERS=1
PORT=8001
DEBUG=false
ENABLE_CORS=false
```

### Optional Environment Variables

```bash
# JWT Configuration (if using authentication)
JWT_SECRET=your-secret-key-here

# DiligenceBridge Configuration (if using)
DILIGENCE_API_KEY=your-diligence-api-key
DILIGENCE_OPENAI_API_KEY=sk-your-key-here

# Redis Configuration (for advanced use)
CELERY_BROKER_URL=redis://redis:6379/0
CELERY_RESULT_BACKEND=redis://redis:6379/0
REDIS_HOST=redis
REDIS_PORT=6379
```

### Important Notes

- **URL Encoding:** If your MongoDB password contains special characters (`@`, `:`, `/`, `?`, `#`, etc.), they must be URL-encoded
  - Example: `p@ssw0rd!` becomes `p%40ssw0rd%21`
  - Use an online URL encoder or Python: `urllib.parse.quote_plus("p@ssw0rd!")`

---

## 🔄 Running the ChromaDB Pipeline

The pipeline processes MongoDB documents and stores them as embeddings in ChromaDB.

### Basic Pipeline Run

```bash
docker exec -it askbridge-api python /app/shared/chromadb/pipeline.py
```

### Pipeline with Options

```bash
# Process 500 documents
docker exec -it askbridge-api python /app/shared/chromadb/pipeline.py --limit 500

# Use custom embedding model
docker exec -it askbridge-api python /app/shared/chromadb/pipeline.py \
  --limit 200 \
  --embedding-model "sentence-transformers/all-MiniLM-L6-v2"
```

### Clear and Rerun Pipeline

To clear existing data and repopulate:

```bash
docker exec -it askbridge-api python /app/shared/chromadb/clear_and_rerun.py --limit 500
```

### Pipeline Options

- `--limit <number>` - Number of documents to process (default: 100)
- `--embedding-model <model>` - Embedding model to use
- `--skip-clear` - Skip clearing database (for clear_and_rerun.py)

### Monitor Pipeline Progress

```bash
# View real-time logs
docker logs -f askbridge-api

# View last 100 lines
docker logs --tail 100 askbridge-api
```

---

## 🧪 Testing the APIs

### 1. Health Checks

```bash
# Test ChromaDB
curl http://localhost:8000/api/v2/heartbeat

# Test AskBridge
curl http://localhost:8001/health
```

### 2. API Information

```bash
curl http://localhost:8001/api
```

### 3. Simple Chat Query

```bash
curl -X POST http://localhost:8001/chat/sync \
  -F "query=What is artificial intelligence?" \
  -F "user_id=test_user_123"
```

### 4. RAG Patent Search

```bash
curl -X POST http://localhost:8001/chat/sync \
  -F "query=Show me patents related to cancer treatment" \
  -F "user_id=test_user_123"
```

### 5. Streaming Chat

```bash
curl -X POST http://localhost:8001/chat \
  -F "query=Explain quantum computing" \
  -F "user_id=test_user_123"
```

### 6. Get User Conversations

```bash
curl "http://localhost:8001/conversations?user_id=test_user_123"
```

### 7. Filter Analysis

```bash
curl -X POST http://localhost:8001/analyze-filters \
  -H "Content-Type: application/json" \
  -d '{"query": "I need biotech funding opportunities"}'
```

### 8. Admin Dashboard

```bash
curl "http://localhost:8001/admin/dashboard?days=7"
```

### External Access

Replace `localhost` with your server IP address:

```bash
curl http://YOUR_SERVER_IP:8001/health
```

---

## 🔧 Container Management

### View Running Containers

```bash
docker ps
```

### View All Containers (including stopped)

```bash
docker ps -a
```

### View Container Logs

```bash
# Real-time logs
docker logs -f askbridge-api

# Last 100 lines
docker logs --tail 100 askbridge-api

# All logs
docker logs chromadb
docker logs redis
```

### Stop Containers

```bash
docker stop askbridge-api chromadb redis
```

### Start Containers

```bash
docker start chromadb redis askbridge-api
```

### Restart Containers

```bash
docker restart askbridge-api
```

### Remove Containers

```bash
docker stop askbridge-api chromadb redis
docker rm askbridge-api chromadb redis
```

### Access Container Shell

```bash
# Interactive bash shell
docker exec -it askbridge-api bash

# Run single command
docker exec askbridge-api ls -la /app
```

### View Container Resource Usage

```bash
docker stats
```

### Inspect Container

```bash
docker inspect askbridge-api
```

---

## 📦 Exporting Images

### Export AskBridge Image

To share the image with clients:

```bash
# Export as compressed tar
docker save sciencebridge/askbridge:latest | gzip > askbridge-image.tar.gz

# Transfer to another server and load
gunzip -c askbridge-image.tar.gz | docker load
```

### Export All Images

```bash
# Save multiple images
docker save sciencebridge/askbridge:latest chromadb/chroma:latest redis:7-alpine | gzip > sciencebridge-all.tar.gz
```

### Import Images

On the target server:

```bash
gunzip -c askbridge-image.tar.gz | docker load
```

### Push to Docker Registry (Optional)

```bash
# Tag for registry
docker tag sciencebridge/askbridge:latest your-registry.com/askbridge:latest

# Push to registry
docker push your-registry.com/askbridge:latest
```

---

## 🐛 Troubleshooting

### Container Won't Start

**Check logs:**
```bash
docker logs askbridge-api
```

**Common issues:**
- Missing environment variables
- Invalid MongoDB URI
- Port already in use
- Network not created

### Port Conflicts

**Error:** "Bind for 0.0.0.0:8001 failed: port is already allocated"

**Solution:**
```bash
# Find process using the port
sudo lsof -i :8001

# Stop the process or use a different port
docker run ... -p 8002:8001 ...
```

### ChromaDB Connection Issues

**Verify ChromaDB is running:**
```bash
docker ps | grep chromadb
curl http://localhost:8000/api/v2/heartbeat
```

**Restart ChromaDB:**
```bash
docker restart chromadb
```

### MongoDB Connection Issues

**Check connection string format:**
```
mongodb+srv://username:password@host/database?options
```

**URL-encode special characters in password:**
```python
from urllib.parse import quote_plus
encoded = quote_plus("your_password!")
```

### AskBridge API Not Responding

**Check if container is healthy:**
```bash
docker ps
```

**View detailed logs:**
```bash
docker logs --tail 200 askbridge-api
```

**Restart the service:**
```bash
docker restart askbridge-api
```

### Pipeline Fails

**Common causes:**
- MongoDB connection issue
- ChromaDB not accessible
- Insufficient memory
- Missing Python packages

**Check logs:**
```bash
docker exec -it askbridge-api python /app/shared/chromadb/pipeline.py --limit 10
```

### Out of Memory

**Check resource usage:**
```bash
docker stats
```

**Limit container memory:**
```bash
docker run ... --memory="2g" --memory-swap="2g" ...
```

### Clean Up All Resources

**Remove all containers, networks, and volumes:**
```bash
# Stop all containers
docker stop askbridge-api chromadb redis

# Remove containers
docker rm askbridge-api chromadb redis

# Remove network
docker network rm sciencebridge-network

# Remove volumes (WARNING: This deletes all data!)
docker volume rm chromadb_data
```

---

## 🔒 Security Best Practices

1. **Never commit `.env` files** to version control
2. **Use strong passwords** for MongoDB and other services
3. **Limit exposed ports** - only expose what's necessary
4. **Use firewall rules** to restrict access
5. **Keep Docker images updated** - regularly rebuild with latest base images
6. **Use read-only volumes** where possible
7. **Run containers as non-root** (AskBridge already does this)

---

## 🚀 Production Deployment

### Recommended Setup

1. **Use Docker Compose** or orchestration tools (Kubernetes, Docker Swarm)
2. **Set up reverse proxy** (Nginx, Traefik) with SSL/TLS
3. **Enable monitoring** (Prometheus, Grafana)
4. **Set up log aggregation** (ELK stack, Loki)
5. **Configure backups** for ChromaDB volumes and MongoDB
6. **Use secrets management** (Docker Secrets, HashiCorp Vault)
7. **Implement health checks** and auto-restart policies

### Scaling

**Scale AskBridge API:**
```bash
# Run multiple instances
docker run -d --name askbridge-api-1 ... -p 8001:8001 ...
docker run -d --name askbridge-api-2 ... -p 8002:8001 ...
docker run -d --name askbridge-api-3 ... -p 8003:8001 ...
```

**Use a load balancer** (Nginx, HAProxy) to distribute traffic.

---

## 📞 Support

For issues and questions:
- Check logs: `docker logs askbridge-api`
- Review environment variables
- Verify network connectivity
- Check MongoDB and ChromaDB accessibility

---

## 📄 License

[Your License Here]

---

**Last Updated:** October 2025  
**Version:** 1.0.0

