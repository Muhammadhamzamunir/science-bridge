import { Request, Response } from 'express';
import axios, { AxiosResponse } from 'axios';
import { ASKBRIDGE_CONFIG } from '../config/askbridge';

interface AdminStats {
  conversation_stats: {
    period_days: number;
    total_conversations: number;
    active_conversations: number;
    total_messages: number;
    user_messages: number;
    assistant_messages: number;
    daily_conversations: Array<{
      _id: { year: number; month: number; day: number };
      count: number;
    }>;
  };
  token_usage: {
    period_days: number;
    total_prompt_tokens: number;
    total_completion_tokens: number;
    total_tokens: number;
    total_cost: number;
    message_count: number;
    average_tokens_per_message: number;
    daily_usage: Array<{
      _id: { year: number; month: number; day: number };
      prompt_tokens: number;
      completion_tokens: number;
      total_tokens: number;
      cost: number;
      messages: number;
    }>;
    top_users: Array<{
      _id: string;
      total_tokens: number;
      total_cost: number;
      message_count: number;
    }>;
  };
  system_health: {
    timestamp: string;
    recent_activity: {
      conversations_last_hour: number;
      messages_last_hour: number;
    };
    database: {
      collections: number;
      data_size_mb: number;
      storage_size_mb: number;
    };
  };
}

/**
 * Get conversation statistics from AskBridge
 */
export const getConversationStats = async (req: Request, res: Response) => {
  try {
    const { days = 30 } = req.query;

    // Check if user has admin role
    if (req.user?.role !== 'admin') {
      return res.status(403).json({
        success: false,
        error: 'Admin access required'
      });
    }

    const response = await axios.get(
      `${ASKBRIDGE_CONFIG.BASE_URL}/admin/conversation-stats`,
      {
        params: { days: parseInt(days as string) },
        timeout: ASKBRIDGE_CONFIG.TIMEOUT
      }
    );

    res.json({
      success: true,
      data: response.data
    });

  } catch (error) {
    console.error('Get conversation stats error:', error);
    
    if (axios.isAxiosError(error)) {
      const status = error.response?.status || 500;
      const message = error.response?.data?.detail || error.message || 'AskBridge service error';
      
      return res.status(status).json({
        success: false,
        error: `AskBridge service error: ${message}`,
        details: error.response?.data
      });
    }

    res.status(500).json({
      success: false,
      error: 'Failed to retrieve conversation statistics',
      details: error instanceof Error ? error.message : 'Unknown error'
    });
  }
};

/**
 * Get token usage statistics from AskBridge
 */
export const getTokenUsageStats = async (req: Request, res: Response) => {
  try {
    const { days = 30 } = req.query;

    // Check if user has admin role
    if (req.user?.role !== 'admin') {
      return res.status(403).json({
        success: false,
        error: 'Admin access required'
      });
    }

    const response = await axios.get(
      `${ASKBRIDGE_CONFIG.BASE_URL}/admin/token-usage`,
      {
        params: { days: parseInt(days as string) },
        timeout: ASKBRIDGE_CONFIG.TIMEOUT
      }
    );

    res.json({
      success: true,
      data: response.data
    });

  } catch (error) {
    console.error('Get token usage stats error:', error);
    
    if (axios.isAxiosError(error)) {
      const status = error.response?.status || 500;
      const message = error.response?.data?.detail || error.message || 'AskBridge service error';
      
      return res.status(status).json({
        success: false,
        error: `AskBridge service error: ${message}`,
        details: error.response?.data
      });
    }

    res.status(500).json({
      success: false,
      error: 'Failed to retrieve token usage statistics',
      details: error instanceof Error ? error.message : 'Unknown error'
    });
  }
};

/**
 * Get user statistics from AskBridge
 */
export const getUserStats = async (req: Request, res: Response) => {
  try {
    const { user_id } = req.params;
    const { days = 30 } = req.query;

    // Check if user has admin role
    if (req.user?.role !== 'admin') {
      return res.status(403).json({
        success: false,
        error: 'Admin access required'
      });
    }

    if (!user_id) {
      return res.status(400).json({
        success: false,
        error: 'User ID is required'
      });
    }

    const response = await axios.get(
      `${ASKBRIDGE_CONFIG.BASE_URL}/admin/user/${user_id}/stats`,
      {
        params: { days: parseInt(days as string) },
        timeout: ASKBRIDGE_CONFIG.TIMEOUT
      }
    );

    res.json({
      success: true,
      data: response.data
    });

  } catch (error) {
    console.error('Get user stats error:', error);
    
    if (axios.isAxiosError(error)) {
      const status = error.response?.status || 500;
      const message = error.response?.data?.detail || error.message || 'AskBridge service error';
      
      return res.status(status).json({
        success: false,
        error: `AskBridge service error: ${message}`,
        details: error.response?.data
      });
    }

    res.status(500).json({
      success: false,
      error: 'Failed to retrieve user statistics',
      details: error instanceof Error ? error.message : 'Unknown error'
    });
  }
};

/**
 * Get system health from AskBridge
 */
export const getSystemHealth = async (req: Request, res: Response) => {
  try {
    // Check if user has admin role
    if (req.user?.role !== 'admin') {
      return res.status(403).json({
        success: false,
        error: 'Admin access required'
      });
    }

    const response = await axios.get(
      `${ASKBRIDGE_CONFIG.BASE_URL}/admin/system-health`,
      {
        timeout: ASKBRIDGE_CONFIG.TIMEOUT
      }
    );

    res.json({
      success: true,
      data: response.data
    });

  } catch (error) {
    console.error('Get system health error:', error);
    
    if (axios.isAxiosError(error)) {
      const status = error.response?.status || 500;
      const message = error.response?.data?.detail || error.message || 'AskBridge service error';
      
      return res.status(status).json({
        success: false,
        error: `AskBridge service error: ${message}`,
        details: error.response?.data
      });
    }

    res.status(500).json({
      success: false,
      error: 'Failed to retrieve system health',
      details: error instanceof Error ? error.message : 'Unknown error'
    });
  }
};

/**
 * Get comprehensive admin dashboard data from AskBridge
 */
export const getAdminDashboard = async (req: Request, res: Response) => {
  try {
    const { days = 30 } = req.query;

    // Check if user has admin role
    if (req.user?.role !== 'admin') {
      return res.status(403).json({
        success: false,
        error: 'Admin access required'
      });
    }

    const response = await axios.get(
      `${ASKBRIDGE_CONFIG.BASE_URL}/admin/dashboard`,
      {
        params: { days: parseInt(days as string) },
        timeout: ASKBRIDGE_CONFIG.TIMEOUT
      }
    );

    res.json({
      success: true,
      data: response.data
    });

  } catch (error) {
    console.error('Get admin dashboard error:', error);
    
    if (axios.isAxiosError(error)) {
      const status = error.response?.status || 500;
      const message = error.response?.data?.detail || error.message || 'AskBridge service error';
      
      return res.status(status).json({
        success: false,
        error: `AskBridge service error: ${message}`,
        details: error.response?.data
      });
    }

    res.status(500).json({
      success: false,
      error: 'Failed to retrieve admin dashboard',
      details: error instanceof Error ? error.message : 'Unknown error'
    });
  }
};

/**
 * Get summary statistics for quick overview
 */
export const getAdminSummary = async (req: Request, res: Response) => {
  try {
    // Check if user has admin role
    if (req.user?.role !== 'admin') {
      return res.status(403).json({
        success: false,
        error: 'Admin access required'
      });
    }

    // Get basic stats for last 7 days
    const [conversationStats, tokenStats, systemHealth] = await Promise.all([
      axios.get(`${ASKBRIDGE_CONFIG.BASE_URL}/admin/conversation-stats`, {
        params: { days: 7 },
        timeout: ASKBRIDGE_CONFIG.TIMEOUT
      }),
      axios.get(`${ASKBRIDGE_CONFIG.BASE_URL}/admin/token-usage`, {
        params: { days: 7 },
        timeout: ASKBRIDGE_CONFIG.TIMEOUT
      }),
      axios.get(`${ASKBRIDGE_CONFIG.BASE_URL}/admin/system-health`, {
        timeout: ASKBRIDGE_CONFIG.TIMEOUT
      })
    ]);

    const summary = {
      period: 'Last 7 days',
      conversations: {
        total: conversationStats.data.total_conversations,
        active: conversationStats.data.active_conversations,
        messages: conversationStats.data.total_messages
      },
      tokens: {
        total: tokenStats.data.total_tokens,
        cost: tokenStats.data.total_cost,
        average_per_message: tokenStats.data.average_tokens_per_message
      },
      system: {
        recent_conversations: systemHealth.data.recent_activity.conversations_last_hour,
        recent_messages: systemHealth.data.recent_activity.messages_last_hour,
        database_size_mb: systemHealth.data.database.data_size_mb
      }
    };

    res.json({
      success: true,
      data: summary
    });

  } catch (error) {
    console.error('Get admin summary error:', error);
    
    res.status(500).json({
      success: false,
      error: 'Failed to retrieve admin summary',
      details: error instanceof Error ? error.message : 'Unknown error'
    });
  }
};

/**
 * Trigger indexing of a single IP document in AskBridge (ChromaDB)
 */
export const indexSingleIp = async (req: Request, res: Response) => {
  try {
    if (req.user?.role !== 'admin') {
      return res.status(403).json({ success: false, error: 'Admin access required' });
    }
    const { ip_id } = req.params;
    if (!ip_id) {
      return res.status(400).json({ success: false, error: 'ip_id is required' });
    }
    const response = await axios.post(
      `${ASKBRIDGE_CONFIG.BASE_URL}/pipeline/index-ip/${ip_id}`,
      null,
      { timeout: ASKBRIDGE_CONFIG.LONG_TIMEOUT }
    );
    res.json({ success: true, data: response.data });
  } catch (error) {
    console.error('Index single IP error:', error);
    if (axios.isAxiosError(error)) {
      const status = error.response?.status || 500;
      const message = error.response?.data?.detail || error.message || 'AskBridge service error';
      return res.status(status).json({ success: false, error: `AskBridge service error: ${message}`, details: error.response?.data });
    }
    res.status(500).json({ success: false, error: 'Failed to index IP' });
  }
};

/**
 * Clear ChromaDB and re-run the full pipeline
 */
export const clearAndRerunPipeline = async (req: Request, res: Response) => {
  try {
    if (req.user?.role !== 'admin') {
      return res.status(403).json({ success: false, error: 'Admin access required' });
    }
    const { limit = 100, batch_size = 5000, embedding_model } = req.body || {};
    const response = await axios.post(
      `${ASKBRIDGE_CONFIG.BASE_URL}/pipeline/clear-and-rerun`,
      {
        limit: Number(limit),
        batch_size: Number(batch_size),
        embedding_model: embedding_model || undefined
      },
      { timeout: ASKBRIDGE_CONFIG.LONG_TIMEOUT }
    );
    res.json({ success: true, data: response.data });
  } catch (error) {
    console.error('Clear and rerun pipeline error:', error);
    if (axios.isAxiosError(error)) {
      const status = error.response?.status || 500;
      const message = error.response?.data?.detail || error.message || 'AskBridge service error';
      return res.status(status).json({ success: false, error: `AskBridge service error: ${message}`, details: error.response?.data });
    }
    res.status(500).json({ success: false, error: 'Failed to clear and rerun pipeline' });
  }
};

/**
 * Start background vectorization job
 */
export const startVectorizationJob = async (req: Request, res: Response) => {
  try {
    if (req.user?.role !== 'admin') {
      return res.status(403).json({ success: false, error: 'Admin access required' });
    }
    const {
      limit = 100,
      batch_size = 5000,
      embedding_model,
      sort_by_date = true,
      ascending = false
    } = req.body || {};
    const response = await axios.post(
      `${ASKBRIDGE_CONFIG.BASE_URL}/pipeline/vectorize`,
      {
        limit: Number(limit),
        batch_size: Number(batch_size),
        embedding_model: embedding_model || undefined,
        sort_by_date: Boolean(sort_by_date),
        ascending: Boolean(ascending)
      },
      { timeout: ASKBRIDGE_CONFIG.TIMEOUT }
    );
    res.json({ success: true, data: response.data });
  } catch (error) {
    console.error('Start vectorization job error:', error);
    if (axios.isAxiosError(error)) {
      const status = error.response?.status || 500;
      const message = error.response?.data?.detail || error.message || 'AskBridge service error';
      return res.status(status).json({ success: false, error: `AskBridge service error: ${message}`, details: error.response?.data });
    }
    res.status(500).json({ success: false, error: 'Failed to start vectorization job' });
  }
};

/**
 * Get background vectorization job status
 */
export const getVectorizationStatus = async (req: Request, res: Response) => {
  try {
    if (req.user?.role !== 'admin') {
      return res.status(403).json({ success: false, error: 'Admin access required' });
    }
    const { job_id } = req.params;
    if (!job_id) {
      return res.status(400).json({ success: false, error: 'job_id is required' });
    }
    const response = await axios.get(
      `${ASKBRIDGE_CONFIG.BASE_URL}/pipeline/vectorize/status/${job_id}`,
      { timeout: ASKBRIDGE_CONFIG.TIMEOUT }
    );
    res.json({ success: true, data: response.data });
  } catch (error) {
    console.error('Get vectorization status error:', error);
    if (axios.isAxiosError(error)) {
      const status = error.response?.status || 500;
      const message = error.response?.data?.detail || error.message || 'AskBridge service error';
      return res.status(status).json({ success: false, error: `AskBridge service error: ${message}`, details: error.response?.data });
    }
    res.status(500).json({ success: false, error: 'Failed to get vectorization status' });
  }
};

/**
 * Clear entire ChromaDB
 */
export const clearChromaDB = async (req: Request, res: Response) => {
  try {
    if (req.user?.role !== 'admin') {
      return res.status(403).json({ success: false, error: 'Admin access required' });
    }
    // Prefer DELETE endpoint
    const response = await axios.delete(
      `${ASKBRIDGE_CONFIG.BASE_URL}/chromadb/clear`,
      { timeout: ASKBRIDGE_CONFIG.LONG_TIMEOUT }
    );
    res.json({ success: true, data: response.data });
  } catch (error) {
    console.error('Clear ChromaDB error:', error);
    if (axios.isAxiosError(error)) {
      const status = error.response?.status || 500;
      const message = error.response?.data?.detail || error.message || 'AskBridge service error';
      return res.status(status).json({ success: false, error: `AskBridge service error: ${message}`, details: error.response?.data });
    }
    res.status(500).json({ success: false, error: 'Failed to clear ChromaDB' });
  }
};

/**
 * Get ChromaDB chunks with optional filtering
 */
export const getChromaChunks = async (req: Request, res: Response) => {
  try {
    if (req.user?.role !== 'admin') {
      return res.status(403).json({ success: false, error: 'Admin access required' });
    }
    const { limit, offset = 0, search, ip_id } = req.query;
    const response = await axios.get(
      `${ASKBRIDGE_CONFIG.BASE_URL}/chromadb/chunks`,
      {
        params: {
          limit: limit !== undefined ? Number(limit) : undefined,
          offset: Number(offset as string),
          search: (search as string) || undefined,
          ip_id: (ip_id as string) || undefined
        },
        timeout: ASKBRIDGE_CONFIG.TIMEOUT
      }
    );
    res.json({ success: true, data: response.data });
  } catch (error) {
    console.error('Get ChromaDB chunks error:', error);
    if (axios.isAxiosError(error)) {
      const status = error.response?.status || 500;
      const message = error.response?.data?.detail || error.message || 'AskBridge service error';
      return res.status(status).json({ success: false, error: `AskBridge service error: ${message}`, details: error.response?.data });
    }
    res.status(500).json({ success: false, error: 'Failed to retrieve ChromaDB chunks' });
  }
};

/**
 * Get list of IPs present in ChromaDB
 */
export const getChromaIps = async (req: Request, res: Response) => {
  try {
    if (req.user?.role !== 'admin') {
      return res.status(403).json({ success: false, error: 'Admin access required' });
    }
    const response = await axios.get(
      `${ASKBRIDGE_CONFIG.BASE_URL}/chromadb/ips`,
      { timeout: ASKBRIDGE_CONFIG.TIMEOUT }
    );
    res.json({ success: true, data: response.data });
  } catch (error) {
    console.error('Get ChromaDB IPs error:', error);
    if (axios.isAxiosError(error)) {
      const status = error.response?.status || 500;
      const message = error.response?.data?.detail || error.message || 'AskBridge service error';
      return res.status(status).json({ success: false, error: `AskBridge service error: ${message}`, details: error.response?.data });
    }
    res.status(500).json({ success: false, error: 'Failed to retrieve ChromaDB IPs' });
  }
};

/**
 * Proxy the chunks viewer HTML (admin protected)
 */
export const getChunksViewer = async (req: Request, res: Response) => {
  try {
    if (req.user?.role !== 'admin') {
      return res.status(403).json({ success: false, error: 'Admin access required' });
    }
    const response = await axios.get(
      `${ASKBRIDGE_CONFIG.BASE_URL}/chromadb/chunks/viewer`,
      { timeout: ASKBRIDGE_CONFIG.TIMEOUT, responseType: 'text' }
    );
    res.setHeader('Content-Type', 'text/html; charset=utf-8');
    res.send(response.data);
  } catch (error) {
    console.error('Get chunks viewer error:', error);
    if (axios.isAxiosError(error)) {
      const status = error.response?.status || 500;
      const message = error.response?.data?.detail || error.message || 'AskBridge service error';
      return res.status(status).json({ success: false, error: `AskBridge service error: ${message}`, details: error.response?.data });
    }
    res.status(500).json({ success: false, error: 'Failed to load chunks viewer' });
  }
};

/**
 * List all AskBridge-related API endpoints exposed via the main Node app
 */
export const listAskBridgeApis = async (req: Request, res: Response) => {
  try {
    if (req.user?.role !== 'admin') {
      return res.status(403).json({ success: false, error: 'Admin access required' });
    }

    const data = {
      askbridge_service_base: ASKBRIDGE_CONFIG.BASE_URL,
      node_admin_endpoints: {
        conversation_stats: { method: 'GET', path: '/api/askbridge/admin/conversation-stats' },
        token_usage: { method: 'GET', path: '/api/askbridge/admin/token-usage' },
        user_stats: { method: 'GET', path: '/api/askbridge/admin/user/:user_id/stats' },
        system_health: { method: 'GET', path: '/api/askbridge/admin/system-health' },
        dashboard: { method: 'GET', path: '/api/askbridge/admin/dashboard' },
        summary: { method: 'GET', path: '/api/askbridge/admin/summary' },
        pipeline: {
          index_ip: { method: 'POST', path: '/api/askbridge/admin/pipeline/index-ip/:ip_id' },
          clear_and_rerun: { method: 'POST', path: '/api/askbridge/admin/pipeline/clear-and-rerun' },
          vectorize: { method: 'POST', path: '/api/askbridge/admin/pipeline/vectorize' },
          vectorize_status: { method: 'GET', path: '/api/askbridge/admin/pipeline/vectorize/status/:job_id' }
        },
        chromadb: {
          clear: { method: 'DELETE', path: '/api/askbridge/admin/chromadb/clear' },
          chunks: { method: 'GET', path: '/api/askbridge/admin/chromadb/chunks' },
          ips: { method: 'GET', path: '/api/askbridge/admin/chromadb/ips' },
          chunks_viewer: { method: 'GET', path: '/api/askbridge/admin/chromadb/chunks/viewer' }
        }
      },
      node_user_endpoints: {
        // Mounted under /api/askbridge
        chat_sync: { method: 'POST', path: '/api/askbridge/chat' },
        chat_stream: { method: 'POST', path: '/api/askbridge/chat/stream' },
        health: { method: 'GET', path: '/api/askbridge/health' },
        conversation_history: { method: 'GET', path: '/api/askbridge/conversation/:conversation_id' },
        user_conversations: { method: 'GET', path: '/api/askbridge/conversations' },
        vectorize_ip: { method: 'POST', path: '/api/askbridge/vectorize/:ip_id' },
        // Filters under /api/askbridge/filters
        filters_analyze: { method: 'POST', path: '/api/askbridge/filters/analyze' },
        filters_categories: { method: 'GET', path: '/api/askbridge/filters/categories' },
        filters_search: { method: 'GET', path: '/api/askbridge/filters/search' },
        filters_popular: { method: 'GET', path: '/api/askbridge/filters/popular' }
      },
      askbridge_service_endpoints: {
        root: { method: 'GET', path: '/' },
        api_info: { method: 'GET', path: '/api' },
        health: { method: 'GET', path: '/health' },
        chat_stream: { method: 'POST', path: '/chat' },
        chat_sync: { method: 'POST', path: '/chat/sync' },
        conversation_history: { method: 'GET', path: '/conversation/{conversation_id}/history' },
        user_conversations: { method: 'GET', path: '/user/{user_id}/conversations' },
        admin: {
          conversation_stats: { method: 'GET', path: '/admin/conversation-stats' },
          token_usage: { method: 'GET', path: '/admin/token-usage' },
          user_stats: { method: 'GET', path: '/admin/user/{user_id}/stats' },
          system_health: { method: 'GET', path: '/admin/system-health' },
          dashboard: { method: 'GET', path: '/admin/dashboard' }
        },
        filters: {
          analyze: { method: 'POST', path: '/analyze-filters' },
          categories: { method: 'GET', path: '/filters/categories' },
          search: { method: 'GET', path: '/filters/search' },
          popular: { method: 'GET', path: '/filters/popular' }
        },
        chromadb: {
          clear: { method: 'DELETE', path: '/chromadb/clear' },
          chunks: { method: 'GET', path: '/chromadb/chunks' },
          ips: { method: 'GET', path: '/chromadb/ips' },
          chunks_viewer: { method: 'GET', path: '/chromadb/chunks/viewer' }
        },
        pipeline: {
          index_ip: { method: 'POST', path: '/pipeline/index-ip/{ip_id}' },
          clear_and_rerun: { method: 'POST', path: '/pipeline/clear-and-rerun' },
          vectorize: { method: 'POST', path: '/pipeline/vectorize' },
          vectorize_status: { method: 'GET', path: '/pipeline/vectorize/status/{job_id}' }
        }
      }
    };

    res.json({ success: true, data });
  } catch (error) {
    res.status(500).json({ success: false, error: 'Failed to list APIs' });
  }
};
