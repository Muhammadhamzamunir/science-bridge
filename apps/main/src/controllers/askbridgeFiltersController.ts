import { Request, Response } from 'express';
import axios, { AxiosResponse } from 'axios';
import { ASKBRIDGE_CONFIG } from '../config/askbridge';

interface FilterAnalysisRequest {
  query: string;
}

interface FilterAnalysisResponse {
  success: boolean;
  filters: Record<string, string[]>;
  error?: string;
}

/**
 * Analyze user query and return relevant ScienceBridge filters
 */
export const analyzeFilters = async (req: Request, res: Response) => {
  try {
    const { query } = req.body;

    if (!query || typeof query !== 'string' || query.trim().length === 0) {
      return res.status(400).json({
        success: false,
        error: 'Query is required and must be a non-empty string'
      });
    }

    // Forward request to AskBridge
    const askBridgeResponse = await axios.post(
      `${ASKBRIDGE_CONFIG.BASE_URL}/analyze-filters`,
      { query: query.trim() },
      {
        headers: {
          'Content-Type': 'application/json',
        },
        timeout: ASKBRIDGE_CONFIG.TIMEOUT
      }
    );

    res.json({
      success: true,
      data: askBridgeResponse.data
    });

  } catch (error) {
    console.error('Analyze filters error:', error);
    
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
      error: 'Failed to analyze filters',
      details: error instanceof Error ? error.message : 'Unknown error'
    });
  }
};

/**
 * Get all available filter categories and their values
 */
export const getFilterCategories = async (req: Request, res: Response) => {
  try {
    const response = await axios.get(
      `${ASKBRIDGE_CONFIG.BASE_URL}/filters/categories`,
      {
        timeout: ASKBRIDGE_CONFIG.TIMEOUT
      }
    );

    res.json({
      success: true,
      data: response.data
    });

  } catch (error) {
    console.error('Get filter categories error:', error);
    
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
      error: 'Failed to retrieve filter categories',
      details: error instanceof Error ? error.message : 'Unknown error'
    });
  }
};

/**
 * Search for specific filters based on query and category
 */
export const searchFilters = async (req: Request, res: Response) => {
  try {
    const { query = '', category, limit = 50 } = req.query;

    const response = await axios.get(
      `${ASKBRIDGE_CONFIG.BASE_URL}/filters/search`,
      {
        params: {
          query: query as string,
          category: category as string,
          limit: parseInt(limit as string)
        },
        timeout: ASKBRIDGE_CONFIG.TIMEOUT
      }
    );

    res.json({
      success: true,
      data: response.data
    });

  } catch (error) {
    console.error('Search filters error:', error);
    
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
      error: 'Failed to search filters',
      details: error instanceof Error ? error.message : 'Unknown error'
    });
  }
};

/**
 * Get most popular/commonly used filters
 */
export const getPopularFilters = async (req: Request, res: Response) => {
  try {
    const { limit = 20 } = req.query;

    const response = await axios.get(
      `${ASKBRIDGE_CONFIG.BASE_URL}/filters/popular`,
      {
        params: {
          limit: parseInt(limit as string)
        },
        timeout: ASKBRIDGE_CONFIG.TIMEOUT
      }
    );

    res.json({
      success: true,
      data: response.data
    });

  } catch (error) {
    console.error('Get popular filters error:', error);
    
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
      error: 'Failed to retrieve popular filters',
      details: error instanceof Error ? error.message : 'Unknown error'
    });
  }
};
