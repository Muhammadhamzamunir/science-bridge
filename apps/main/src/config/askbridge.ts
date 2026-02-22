import dotenv from 'dotenv';

dotenv.config();

export const ASKBRIDGE_CONFIG = {
  BASE_URL: process.env.ASKBRIDGE_BASE_URL || 'http://127.0.0.1:8001',
  TIMEOUT: parseInt(process.env.ASKBRIDGE_TIMEOUT || '30000'), // 30 seconds default
  LONG_TIMEOUT: parseInt(process.env.ASKBRIDGE_LONG_TIMEOUT || '600000'), // 10 minutes for long-running ops
  RETRY_ATTEMPTS: parseInt(process.env.ASKBRIDGE_RETRY_ATTEMPTS || '3'),
  RETRY_DELAY: parseInt(process.env.ASKBRIDGE_RETRY_DELAY || '1000'), // 1 second
};

export default ASKBRIDGE_CONFIG;
