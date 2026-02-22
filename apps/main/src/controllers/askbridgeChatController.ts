import { Request, Response } from 'express';
import axios, { AxiosResponse } from 'axios';
import FormData from 'form-data';
import { ASKBRIDGE_CONFIG } from '../config/askbridge';
import { User } from '../models/userModel';
import { UserRole } from '../utils/enums';
import { TokenPayload } from '../utils/jwt';

interface MulterRequest extends Request {
  fileValidationError?: string;
}

interface AskBridgeChatRequest {
  query: string;
  user_id: string;
  conversation_id?: string;
  user_context?: {
    name: string;
    role: string;
    location?: string;
    preferences?: string[];
  };
  file?: any;
}

interface AskBridgeChatResponse {
  response: string;
  source: string;
  context_used: boolean;
  conversation_id: string;
  metadata?: any;
}

/**
 * Proxy chat endpoint that forwards requests to AskBridge
 * Handles authentication and user context preparation
 */
export const chatWithAskBridge = async (req: MulterRequest, res: Response) => {
  try {
    const { query, conversation_id } = req.body;
    const file = (req as any).file; // multer attaches file object

    if (!req.user) {
      return res.status(401).json({
        success: false,
        error: 'Authentication required'
      });
    }

    // Check for file upload errors
    if (req.fileValidationError) {
      return res.status(400).json({
        success: false,
        error: req.fileValidationError
      });
    }

    if (!query || typeof query !== 'string' || query.trim().length === 0) {
      return res.status(400).json({
        success: false,
        error: 'Query is required and must be a non-empty string'
      });
    }

    // Get user details for context
    const userDetails = await User.findById(req.user.userId).select('name email role location preferences');
    if (!userDetails) {
      return res.status(404).json({
        success: false,
        error: 'User not found'
      });
    }

    // Prepare user context for AskBridge
    const userContext = {
      name: userDetails.name,
      role: userDetails.role,
      location: userDetails.location || 'Unknown',
      preferences: userDetails.preferences || []
    };

    // Forward request to AskBridge with file support
    const askBridgeResponse = await forwardToAskBridgeWithFile({
      query: query.trim(),
      user_id: req.user.userId,
      conversation_id,
      user_context: userContext,
      file
    });

    // Return response to client
    res.json({
      success: true,
      data: {
        response: askBridgeResponse.response,
        source: askBridgeResponse.source,
        context_used: askBridgeResponse.context_used,
        conversation_id: askBridgeResponse.conversation_id,
        metadata: askBridgeResponse.metadata
      }
    });

  } catch (error) {
    console.error('AskBridge chat error:', error);

    if (axios.isAxiosError(error)) {
      const status = error.response?.status || 500;
      const message = error.response?.data?.error || error.message || 'AskBridge service error';

      return res.status(status).json({
        success: false,
        error: `AskBridge service error: ${message}`,
        details: error.response?.data
      });
    }

    res.status(500).json({
      success: false,
      error: 'Internal server error',
      details: error instanceof Error ? error.message : 'Unknown error'
    });
  }
};

/**
 * Streaming chat endpoint that forwards streaming requests to AskBridge
 */
export const streamChatWithAskBridge = async (req: MulterRequest, res: Response) => {
  try {
    const { query, conversation_id } = req.body;
    const file = (req as any).file; // multer attaches file object

    if (!req.user) {
      return res.status(401).json({
        success: false,
        error: 'Authentication required'
      });
    }

    // Check for file upload errors
    if (req.fileValidationError) {
      return res.status(400).json({
        success: false,
        error: req.fileValidationError
      });
    }

    if (!query || typeof query !== 'string' || query.trim().length === 0) {
      return res.status(400).json({
        success: false,
        error: 'Query is required and must be a non-empty string'
      });
    }

    // Get user details for context
    const userDetails = await User.findById(req.user.userId).select('name email role location preferences');
    if (!userDetails) {
      return res.status(404).json({
        success: false,
        error: 'User not found'
      });
    }

    // Prepare user context for AskBridge
    const userContext = {
      name: userDetails.name,
      role: userDetails.role,
      location: userDetails.location || 'Unknown',
      preferences: userDetails.preferences || []
    };

    // Prepare form data for AskBridge streaming endpoint
    const formData = new URLSearchParams();
    formData.append('query', query.trim());
    formData.append('user_id', req.user.userId);
    if (conversation_id) {
      formData.append('conversation_id', conversation_id);
    }
    formData.append('user_context', JSON.stringify(userContext));

    // Set up streaming response
    res.setHeader('Content-Type', 'text/event-stream');
    res.setHeader('Cache-Control', 'no-cache');
    res.setHeader('Connection', 'keep-alive');
    res.setHeader('Access-Control-Allow-Origin', '*');
    res.setHeader('Access-Control-Allow-Headers', 'Cache-Control');

    // Prepare the request for AskBridge
    let askBridgeResponse;

    if (file) {
      // If file is uploaded, create multipart form data
      const multipartFormData = new FormData();
      multipartFormData.append('query', query.trim());
      multipartFormData.append('user_id', req.user.userId);
      if (conversation_id) {
        multipartFormData.append('conversation_id', conversation_id);
      }
      multipartFormData.append('user_context', JSON.stringify(userContext));
      multipartFormData.append('file', file.buffer, {
        filename: file.originalname,
        contentType: file.mimetype
      });

      askBridgeResponse = await axios.post(
        `${ASKBRIDGE_CONFIG.BASE_URL}/chat`,
        multipartFormData,
        {
          headers: {
            ...multipartFormData.getHeaders(),
          },
          responseType: 'stream',
          timeout: ASKBRIDGE_CONFIG.LONG_TIMEOUT || 6000000
        }
      );
    } else {
      // No file, use regular form data
      askBridgeResponse = await axios.post(
        `${ASKBRIDGE_CONFIG.BASE_URL}/chat`,
        formData,
        {
          headers: {
            'Content-Type': 'application/x-www-form-urlencoded',
          },
          responseType: 'stream',
          timeout: ASKBRIDGE_CONFIG.LONG_TIMEOUT || 6000000
        }
      );
    }

    // Pipe the stream from AskBridge to client
    askBridgeResponse.data.on('data', (chunk: Buffer) => {
      res.write(chunk);
    });

    askBridgeResponse.data.on('end', () => {
      res.end();
    });

    askBridgeResponse.data.on('error', (error: Error) => {
      console.error('AskBridge stream error:', error);
      res.write(`data: ${JSON.stringify({ type: 'error', message: 'Stream error occurred' })}\n\n`);
      res.end();
    });

  } catch (error) {
    console.error('AskBridge stream error:', error);

    res.write(`data: ${JSON.stringify({
      type: 'error',
      message: 'Failed to connect to AskBridge service'
    })}\n\n`);
    res.end();
  }
};

/**
 * Health check endpoint for AskBridge service
 */
export const checkAskBridgeHealth = async (req: Request, res: Response) => {
  try {
    const response = await axios.get(`${ASKBRIDGE_CONFIG.BASE_URL}/health`, {
      timeout: 5000
    });

    res.json({
      success: true,
      data: {
        askbridge_status: 'healthy',
        response_time: response.headers['x-response-time'] || 'unknown',
        version: response.data?.version || 'unknown'
      }
    });

  } catch (error) {
    console.error('AskBridge health check failed:', error);

    res.status(503).json({
      success: false,
      error: 'AskBridge service unavailable',
      details: axios.isAxiosError(error) ? error.message : 'Unknown error'
    });
  }
};

/**
 * Helper function to forward requests to AskBridge with retry logic
 */
async function forwardToAskBridge(request: AskBridgeChatRequest): Promise<AskBridgeChatResponse> {
  let lastError: Error | null = null;

  for (let attempt = 1; attempt <= ASKBRIDGE_CONFIG.RETRY_ATTEMPTS; attempt++) {
    try {
      const formData = new URLSearchParams();
      formData.append('query', request.query);
      formData.append('user_id', request.user_id);
      if (request.conversation_id) {
        formData.append('conversation_id', request.conversation_id);
      }
      formData.append('user_context', JSON.stringify(request.user_context));

      const response: AxiosResponse<AskBridgeChatResponse> = await axios.post(
        `${ASKBRIDGE_CONFIG.BASE_URL}/chat/sync`,
        formData,
        {
          headers: {
            'Content-Type': 'application/x-www-form-urlencoded',
          },
          timeout: ASKBRIDGE_CONFIG.TIMEOUT
        }
      );

      return response.data;

    } catch (error) {
      lastError = error instanceof Error ? error : new Error('Unknown error');

      if (attempt < ASKBRIDGE_CONFIG.RETRY_ATTEMPTS) {
        console.warn(`AskBridge request attempt ${attempt} failed, retrying...`, lastError.message);
        await new Promise(resolve => setTimeout(resolve, ASKBRIDGE_CONFIG.RETRY_DELAY * attempt));
      } else {
        console.error(`AskBridge request failed after ${ASKBRIDGE_CONFIG.RETRY_ATTEMPTS} attempts`, lastError);
        throw lastError;
      }
    }
  }

  throw lastError || new Error('Request failed after all retry attempts');
}

/**
 * Helper function to forward requests to AskBridge with file support
 */
async function forwardToAskBridgeWithFile(request: AskBridgeChatRequest): Promise<AskBridgeChatResponse> {
  let lastError: Error | null = null;

  for (let attempt = 1; attempt <= ASKBRIDGE_CONFIG.RETRY_ATTEMPTS; attempt++) {
    try {
      if (request.file) {
        // If file is uploaded, use multipart form data
        const multipartFormData = new FormData();
        multipartFormData.append('query', request.query);
        multipartFormData.append('user_id', request.user_id);
        if (request.conversation_id) {
          multipartFormData.append('conversation_id', request.conversation_id);
        }
        multipartFormData.append('user_context', JSON.stringify(request.user_context));
        multipartFormData.append('file', request.file.buffer, {
          filename: request.file.originalname,
          contentType: request.file.mimetype
        });

        const response: AxiosResponse<AskBridgeChatResponse> = await axios.post(
          `${ASKBRIDGE_CONFIG.BASE_URL}/chat/sync`,
          multipartFormData,
          {
            headers: {
              ...multipartFormData.getHeaders(),
            },
            timeout: ASKBRIDGE_CONFIG.TIMEOUT
          }
        );

        return response.data;
      } else {
        // No file, use regular form data
        const formData = new URLSearchParams();
        formData.append('query', request.query);
        formData.append('user_id', request.user_id);
        if (request.conversation_id) {
          formData.append('conversation_id', request.conversation_id);
        }
        formData.append('user_context', JSON.stringify(request.user_context));

        const response: AxiosResponse<AskBridgeChatResponse> = await axios.post(
          `${ASKBRIDGE_CONFIG.BASE_URL}/chat/sync`,
          formData,
          {
            headers: {
              'Content-Type': 'application/x-www-form-urlencoded',
            },
            timeout: ASKBRIDGE_CONFIG.TIMEOUT
          }
        );

        return response.data;
      }

    } catch (error) {
      lastError = error instanceof Error ? error : new Error('Unknown error');

      if (attempt < ASKBRIDGE_CONFIG.RETRY_ATTEMPTS) {
        console.warn(`AskBridge request attempt ${attempt} failed, retrying...`, lastError.message);
        await new Promise(resolve => setTimeout(resolve, ASKBRIDGE_CONFIG.RETRY_DELAY * attempt));
      } else {
        console.error(`AskBridge request failed after ${ASKBRIDGE_CONFIG.RETRY_ATTEMPTS} attempts`, lastError);
        throw lastError;
      }
    }
  }

  throw lastError || new Error('Request failed after all retry attempts');
}

/**
 * Get conversation history from AskBridge
 */
export const getAskBridgeConversationHistory = async (req: Request, res: Response) => {
  try {
    const { conversation_id } = req.params;

    if (!req.user) {
      return res.status(401).json({
        success: false,
        error: 'Authentication required'
      });
    }

    if (!conversation_id) {
      return res.status(400).json({
        success: false,
        error: 'Conversation ID is required'
      });
    }

    // Forward request to AskBridge
    const askBridgeResponse = await axios.get(
      `${ASKBRIDGE_CONFIG.BASE_URL}/conversation/${conversation_id}/history`,
      {
        params: {
          user_id: req.user.userId
        },
        timeout: ASKBRIDGE_CONFIG.TIMEOUT
      }
    );

    res.json({
      success: true,
      data: askBridgeResponse.data
    });

  } catch (error) {
    console.error('Get conversation history error:', error);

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
      error: 'Failed to retrieve conversation history',
      details: error instanceof Error ? error.message : 'Unknown error'
    });
  }
};

/**
 * Get all conversations for a user from AskBridge
 */
export const getUserAskBridgeConversations = async (req: Request, res: Response) => {
  try {
    const { limit = 20, offset = 0 } = req.query;

    if (!req.user) {
      return res.status(401).json({
        success: false,
        error: 'Authentication required'
      });
    }

    // Forward request to AskBridge
    const askBridgeResponse = await axios.get(
      `${ASKBRIDGE_CONFIG.BASE_URL}/user/${req.user.userId}/conversations`,
      {
        params: {
          limit: parseInt(limit as string),
          offset: parseInt(offset as string)
        },
        timeout: ASKBRIDGE_CONFIG.TIMEOUT
      }
    );

    res.json({
      success: true,
      data: askBridgeResponse.data
    });

  } catch (error) {
    console.error('Get user conversations error:', error);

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
      error: 'Failed to retrieve user conversations',
      details: error instanceof Error ? error.message : 'Unknown error'
    });
  }
};

/**
 * Vectorize a document for AskBridge takes mongo id and calls the fastapi endpoint
 */
export const vectorizeDocument = async (req: Request, res: Response) => {
  try {
    const { ip_id } = req.params;
    if (!ip_id) {
      return res.status(400).json({
        success: false,
        error: 'IP ID is required'
      });
    }
    const askBridgeResponse = await axios.post(
      `${ASKBRIDGE_CONFIG.BASE_URL}/pipeline/index-ip/${ip_id}`,
      null,
      {
        timeout: ASKBRIDGE_CONFIG.TIMEOUT
      }
    );
    res.json({
      success: true,
      data: askBridgeResponse.data
    });
  } catch (error) {
    console.error('Vectorize document error:', error);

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
      error: 'Failed to vectorize document',
      details: error instanceof Error ? error.message : 'Unknown error'
    });
  }
};