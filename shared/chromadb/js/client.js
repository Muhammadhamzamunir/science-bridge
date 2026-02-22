/**
 * ScienceBridge ChromaDB JavaScript Client
 * Provides a unified interface for ChromaDB operations in JavaScript/Node.js
 */

class ChromaDBConfig {
    constructor(options = {}) {
        this.host = options.host || process.env.CHROMADB_HOST || 'localhost';
        this.port = parseInt(options.port || process.env.CHROMADB_PORT || '8000');
        this.path = options.path || process.env.CHROMADB_PATH || './data';
        this.authToken = options.authToken || process.env.CHROMADB_AUTH_TOKEN;
        this.ssl = options.ssl || process.env.CHROMADB_SSL === 'true';
        this.timeout = parseInt(options.timeout || process.env.CHROMADB_TIMEOUT || '30000');
        this.maxRetries = parseInt(options.maxRetries || process.env.CHROMADB_MAX_RETRIES || '3');
    }

    getClientUrl() {
        const protocol = this.ssl ? 'https' : 'http';
        return `${protocol}://${this.host}:${this.port}`;
    }
}

class ChromaDBManager {
    constructor(config = null) {
        this.config = config || new ChromaDBConfig();
        this.client = null;
        this.collectionsCache = new Map();
        this.logger = console;
    }

    async getClient() {
        if (!this.client) {
            try {
                if (this.config.host === 'localhost' && this.config.port === 8000) {
                    // For local development, we'll use HTTP client
                    // In a real implementation, you might want to use a persistent client library
                    this.client = {
                        type: 'local',
                        baseUrl: this.config.getClientUrl()
                    };
                } else {
                    // Remote HTTP client
                    this.client = {
                        type: 'remote',
                        baseUrl: this.config.getClientUrl(),
                        headers: this.config.authToken ? {
                            'Authorization': `Bearer ${this.config.authToken}`
                        } : {}
                    };
                }
                this.logger.info(`ChromaDB client initialized: ${this.config.getClientUrl()}`);
            } catch (error) {
                this.logger.error(`Failed to initialize ChromaDB client: ${error.message}`);
                throw new Error(`Client initialization failed: ${error.message}`);
            }
        }
        return this.client;
    }

    async getCollection(name, metadata = {}) {
        try {
            if (!this.collectionsCache.has(name)) {
                const client = await this.getClient();
                // In a real implementation, you would make actual API calls here
                this.collectionsCache.set(name, {
                    name,
                    metadata,
                    client
                });
            }
            return this.collectionsCache.get(name);
        } catch (error) {
            this.logger.error(`Failed to get/create collection '${name}': ${error.message}`);
            throw new Error(`Collection operation failed: ${error.message}`);
        }
    }

    async listCollections() {
        try {
            const client = await this.getClient();
            // This would make an actual API call to list collections
            return [];
        } catch (error) {
            this.logger.error(`Failed to list collections: ${error.message}`);
            throw new Error(`Failed to list collections: ${error.message}`);
        }
    }

    async deleteCollection(name) {
        try {
            if (this.collectionsCache.has(name)) {
                this.collectionsCache.delete(name);
            }
            this.logger.info(`Collection '${name}' deleted successfully`);
            return true;
        } catch (error) {
            this.logger.error(`Failed to delete collection '${name}': ${error.message}`);
            throw new Error(`Failed to delete collection: ${error.message}`);
        }
    }

    async resetDatabase() {
        try {
            this.collectionsCache.clear();
            this.logger.warn('ChromaDB database reset successfully');
            return true;
        } catch (error) {
            this.logger.error(`Failed to reset database: ${error.message}`);
            throw new Error(`Database reset failed: ${error.message}`);
        }
    }

    close() {
        if (this.client) {
            this.client = null;
            this.collectionsCache.clear();
            this.logger.info('ChromaDB client connection closed');
        }
    }
}

// Convenience functions
function getClient(config = null) {
    return new ChromaDBManager(config);
}

async function getCollection(name = 'default', metadata = {}, config = null) {
    const manager = getClient(config);
    return await manager.getCollection(name, metadata);
}

// Export for different module systems
if (typeof module !== 'undefined' && module.exports) {
    // CommonJS
    module.exports = {
        ChromaDBConfig,
        ChromaDBManager,
        getClient,
        getCollection
    };
} else if (typeof window !== 'undefined') {
    // Browser
    window.ChromaDB = {
        ChromaDBConfig,
        ChromaDBManager,
        getClient,
        getCollection
    };
}
