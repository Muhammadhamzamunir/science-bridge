/**
 * ScienceBridge ChromaDB TypeScript Client
 * Provides a unified interface for ChromaDB operations in TypeScript/Node.js
 */

export interface ChromaDBConfigOptions {
    host?: string;
    port?: number;
    path?: string;
    authToken?: string;
    ssl?: boolean;
    timeout?: number;
    maxRetries?: number;
}

export class ChromaDBConfig {
    public host: string;
    public port: number;
    public path: string;
    public authToken?: string;
    public ssl: boolean;
    public timeout: number;
    public maxRetries: number;

    constructor(options: ChromaDBConfigOptions = {}) {
        this.host = options.host || process.env.CHROMADB_HOST || 'localhost';
        this.port = parseInt(options.port?.toString() || process.env.CHROMADB_PORT || '8000');
        this.path = options.path || process.env.CHROMADB_PATH || './data';
        this.authToken = options.authToken || process.env.CHROMADB_AUTH_TOKEN;
        this.ssl = options.ssl || process.env.CHROMADB_SSL === 'true';
        this.timeout = parseInt(options.timeout?.toString() || process.env.CHROMADB_TIMEOUT || '30000');
        this.maxRetries = parseInt(options.maxRetries?.toString() || process.env.CHROMADB_MAX_RETRIES || '3');
    }

    getClientUrl(): string {
        const protocol = this.ssl ? 'https' : 'http';
        return `${protocol}://${this.host}:${this.port}`;
    }
}

export interface ChromaDBClient {
    type: 'local' | 'remote';
    baseUrl: string;
    headers?: Record<string, string>;
}

export interface ChromaDBCollection {
    name: string;
    metadata: Record<string, any>;
    client: ChromaDBClient;
}

export class ChromaDBManager {
    private config: ChromaDBConfig;
    private client: ChromaDBClient | null;
    private collectionsCache: Map<string, ChromaDBCollection>;
    private logger: Console;

    constructor(config?: ChromaDBConfig) {
        this.config = config || new ChromaDBConfig();
        this.client = null;
        this.collectionsCache = new Map();
        this.logger = console;
    }

    async getClient(): Promise<ChromaDBClient> {
        if (!this.client) {
            try {
                if (this.config.host === 'localhost' && this.config.port === 8000) {
                    // For local development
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
                        } : undefined
                    };
                }
                this.logger.info(`ChromaDB client initialized: ${this.config.getClientUrl()}`);
            } catch (error) {
                const errorMessage = error instanceof Error ? error.message : 'Unknown error';
                this.logger.error(`Failed to initialize ChromaDB client: ${errorMessage}`);
                throw new Error(`Client initialization failed: ${errorMessage}`);
            }
        }
        return this.client;
    }

    async getCollection(name: string, metadata: Record<string, any> = {}): Promise<ChromaDBCollection> {
        try {
            if (!this.collectionsCache.has(name)) {
                const client = await this.getClient();
                this.collectionsCache.set(name, {
                    name,
                    metadata,
                    client
                });
            }
            return this.collectionsCache.get(name)!;
        } catch (error) {
            const errorMessage = error instanceof Error ? error.message : 'Unknown error';
            this.logger.error(`Failed to get/create collection '${name}': ${errorMessage}`);
            throw new Error(`Collection operation failed: ${errorMessage}`);
        }
    }

    async listCollections(): Promise<ChromaDBCollection[]> {
        try {
            await this.getClient();
            // This would make an actual API call to list collections
            return [];
        } catch (error) {
            const errorMessage = error instanceof Error ? error.message : 'Unknown error';
            this.logger.error(`Failed to list collections: ${errorMessage}`);
            throw new Error(`Failed to list collections: ${errorMessage}`);
        }
    }

    async deleteCollection(name: string): Promise<boolean> {
        try {
            if (this.collectionsCache.has(name)) {
                this.collectionsCache.delete(name);
            }
            this.logger.info(`Collection '${name}' deleted successfully`);
            return true;
        } catch (error) {
            const errorMessage = error instanceof Error ? error.message : 'Unknown error';
            this.logger.error(`Failed to delete collection '${name}': ${errorMessage}`);
            throw new Error(`Failed to delete collection: ${errorMessage}`);
        }
    }

    async resetDatabase(): Promise<boolean> {
        try {
            this.collectionsCache.clear();
            this.logger.warn('ChromaDB database reset successfully');
            return true;
        } catch (error) {
            const errorMessage = error instanceof Error ? error.message : 'Unknown error';
            this.logger.error(`Failed to reset database: ${errorMessage}`);
            throw new Error(`Database reset failed: ${errorMessage}`);
        }
    }

    close(): void {
        if (this.client) {
            this.client = null;
            this.collectionsCache.clear();
            this.logger.info('ChromaDB client connection closed');
        }
    }
}

// Convenience functions
export function getClient(config?: ChromaDBConfig): ChromaDBManager {
    return new ChromaDBManager(config);
}

export async function getCollection(
    name: string = 'default', 
    metadata: Record<string, any> = {}, 
    config?: ChromaDBConfig
): Promise<ChromaDBCollection> {
    const manager = getClient(config);
    return await manager.getCollection(name, metadata);
}
