.PHONY: help build up down restart logs ps clean dev-up dev-down test health

# Default target
help:
	@echo "ScienceBridge Docker Commands"
	@echo "=============================="
	@echo ""
	@echo "Development Commands (AskBridge + ChromaDB):"
	@echo "  make dev-up           - Start AskBridge and ChromaDB in development mode"
	@echo "  make dev-down         - Stop development services"
	@echo "  make dev-logs         - View development logs"
	@echo ""
	@echo "Production Commands:"
	@echo "  make build            - Build all Docker images"
	@echo "  make up               - Start all services"
	@echo "  make up-askbridge     - Start only AskBridge and ChromaDB"
	@echo "  make down             - Stop all services"
	@echo "  make restart          - Restart all services"
	@echo ""
	@echo "Utility Commands:"
	@echo "  make logs             - View logs from all services"
	@echo "  make logs-askbridge   - View AskBridge logs"
	@echo "  make logs-chromadb    - View ChromaDB logs"
	@echo "  make ps               - Show running containers"
	@echo "  make health           - Check health of all services"
	@echo "  make shell-askbridge  - Access AskBridge container shell"
	@echo ""
	@echo "Cleanup Commands:"
	@echo "  make clean-askbridge  - Remove AskBridge containers and volumes"
	@echo "  make clean            - Remove all containers and volumes"
	@echo ""
	@echo "Testing:"
	@echo "  make test             - Run tests in AskBridge container"

# Development (AskBridge + ChromaDB only)
dev-up:
	sudo docker-compose -f docker-compose.dev.yml up -d askbridge-api chromadb redis
	@echo ""
	@echo "✅ Development services started!"
	@echo "🌐 AskBridge API: http://localhost:8001"
	@echo "📚 API Docs: http://localhost:8001/docs"
	@echo "🔍 ChromaDB: http://localhost:8000"
	@echo "💾 Redis: localhost:6379"
	@echo ""
	@echo "View logs: make dev-logs"
	@echo "Check health: make health"

dev-down:
	sudo docker-compose -f docker-compose.dev.yml down

dev-logs:
	sudo docker-compose -f docker-compose.dev.yml logs -f askbridge-api chromadb

# Production
build:
	sudo docker-compose build

build-askbridge:
	sudo docker-compose build askbridge-api

build-nocache:
	sudo docker-compose build --no-cache

up:
	sudo docker-compose up -d
	@echo ""
	@echo "✅ All services started!"
	@echo "🌐 AskBridge API: http://localhost:8001"
	@echo "🔍 ChromaDB: http://localhost:8000"
	@echo "⚙️  DiligenceBridge API: http://localhost:8000"

up-askbridge:
	sudo docker-compose up -d askbridge-api chromadb
	@echo ""
	@echo "✅ AskBridge services started!"
	@echo "🌐 AskBridge API: http://localhost:8001"
	@echo "🔍 ChromaDB: http://localhost:8000"

down:
	sudo docker-compose down

restart:
	sudo docker-compose restart

restart-askbridge:
	sudo docker-compose restart askbridge-api

# Logs
logs:
	sudo docker-compose logs -f

logs-askbridge:
	sudo docker-compose logs -f askbridge-api

logs-chromadb:
	sudo docker-compose logs -f chromadb

logs-diligence:
	sudo docker-compose logs -f diligencebridge-api

# Status
ps:
	sudo docker-compose ps

# Cleanup
clean-askbridge:
	@echo "⚠️  This will remove AskBridge containers and volumes. Continue? [y/N] " && read ans && [ $${ans:-N} = y ]
	sudo docker-compose stop askbridge-api chromadb
	sudo docker-compose rm -f askbridge-api chromadb
	sudo docker volume rm sciencebridge_be_chromadb_data || true
	@echo "✅ AskBridge cleanup complete!"

clean:
	@echo "⚠️  This will remove ALL containers and volumes. Continue? [y/N] " && read ans && [ $${ans:-N} = y ]
	sudo docker-compose down -v
	sudo docker rmi sciencebridge/askbridge:latest || true
	sudo docker rmi sciencebridge/diligencebridge:latest || true
	@echo "✅ Full cleanup complete!"

clean-volumes:
	sudo docker-compose down -v
	@echo "✅ Volumes removed!"

# Shell access
shell-askbridge:
	sudo docker-compose exec askbridge-api bash

shell-chromadb:
	sudo docker-compose exec chromadb bash

# Health checks
health:
	@echo "Checking service health..."
	@echo ""
	@echo "🔍 AskBridge API:"
	@curl -s http://localhost:8001/health | python3 -m json.tool 2>/dev/null || echo "❌ Not responding"
	@echo ""
	@echo "🔍 ChromaDB:"
	@curl -s http://localhost:8000/api/v1/heartbeat 2>/dev/null | python3 -m json.tool || echo "❌ Not responding"
	@echo ""
	@echo "🔍 Redis:"
	@sudo docker-compose exec -T redis redis-cli ping 2>/dev/null || echo "❌ Not running"
	@echo ""

# Testing
test:
	sudo docker-compose exec askbridge-api pytest

# Database operations
db-collections:
	sudo docker-compose exec askbridge-api python3 -c "from shared.chromadb.client import ChromaDBManager; mgr = ChromaDBManager(); print('Collections:', mgr.list_collections())"

# Backup
backup-chromadb:
	@mkdir -p backups
	sudo docker run --rm \
		-v sciencebridge_be_chromadb_data:/data \
		-v $$(pwd)/backups:/backup \
		alpine tar czf /backup/chromadb_backup_$$(date +%Y%m%d_%H%M%S).tar.gz /data
	@echo "✅ ChromaDB backup created in backups/"

# View container stats
stats:
	sudo docker stats --no-stream

# Inspect volumes
inspect-chromadb:
	sudo docker volume inspect sciencebridge_be_chromadb_data
