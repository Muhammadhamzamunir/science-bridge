// Custom type definitions for the application

import { TokenPayload } from '../utils/jwt';

declare global {
  namespace Express {
    interface Request {
      user?: TokenPayload;
    }
  }
}

export interface ApiResponse {
  message: string;
  data?: any;
  error?: string;
}