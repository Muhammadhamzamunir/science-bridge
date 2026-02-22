import express, { Express, Request, Response, NextFunction } from 'express';
import http from 'http';
import path from 'path';
import authRoutes from './routes/authRoutes';
import userFeedRoutes from './routes/userFeedRoutes';
import userProfileRoutes from './routes/userProfileRoutes';
import ipTechnologiesRoutes from './routes/ipTechnologiesroute';
import opportunityRoutes from './routes/opportunityRoutes';
import licencifyRoutes from './routes/licencifyRoutes';
import equitableRoutes from './routes/equitableRoutes';
import networkRoutes from './routes/networkRoutes';
import savedItemRoutes from './routes/savedItemRoutes';
import fundingRoutes from './routes/fundingRoutes';
import reportRoutes from './routes/reportRoutes';
import notificationRoutes from './routes/notificationRoutes';
import globalFileRoutes from './routes/globalFIleRoutes';
import postHogRoutes from './routes/postHogRoutes';
import chatRoutes from './routes/chatRoutes';
import savedSearchRoutes from './routes/savedSearchRoutes';
import askbridgeChatRoutes from './routes/askbridgeChatRoutes';
import askbridgeAdminRoutes from './routes/askbridgeAdminRoutes';
import askbridgeFiltersRoutes from './routes/askbridgeFiltersRoutes';
import askbridgeConversationRoutes from './routes/askbridgeConversationRoutes';
import globalSearchRoutes from './routes/globalSearchRoutes';
import ipClaimRoutes from './routes/ipClaimRoutes';
import ipSearchRoutes from './routes/ipSearchRoutes';
import landingPageRoutes from './routes/landingPageRoutes';
import cors from 'cors';
import { initializeSocket } from './socket/socket';
import diligenceRoutes from './routes/diligenceRoutes';
import adminReportsRoutes from './routes/adminReportsRoutes';
import adminAnnouncementRoutes from './routes/adminAnnouncementRoutes';
import stripeRoutes from './routes/stripeRoutes';
import { handleWebhook } from './controllers/stripeController';
import { authenticateToken } from './middleware/auth';
import { BucketType, S3Service } from './utils/s3';
//import twilioRoutes from './routes/twilioRoutes';
// Create Express app
const app: Express = express();
const server = http.createServer(app);

// Increase server timeout for long-running AskBridge operations
const SERVER_TIMEOUT_MS = parseInt(process.env.HTTP_SERVER_TIMEOUT || '600000'); // 10 minutes
server.setTimeout(SERVER_TIMEOUT_MS);

// Initialize Socket.IO
initializeSocket(server);

// Stripe webhook - MUST be before express.json() to receive raw body
app.post('/api/stripe/webhook', express.raw({ type: 'application/json' }), handleWebhook);

// Middleware
app.use(express.json({ limit: '50mb' }));
app.use(express.urlencoded({ extended: true, limit: '50mb' }));
app.use(cors({
  origin: [
    'http://localhost:5173',
    'http://localhost:4173',
    'https://science-bridge-fe.vercel.app',
    'https://science-bridge-platform.vercel.app'
  ],
}));
// Request logging middleware
app.use((req: Request, res: Response, next: NextFunction) => {
  const timestamp = new Date().toISOString();
  const method = req.method;
  const url = req.originalUrl || req.url;
  console.log(`[${timestamp}] ${method} ${url}`);
  // Log response status when request completes
  const originalSend = res.send;
  res.send = function (data) {
    console.log(`[${timestamp}] ${method} ${url} - Status: ${res.statusCode}`);
    return originalSend.call(this, data);
  };
  next();
});

app.use('/uploads', express.static(path.join(process.cwd(), 'uploads')));

// Routes
app.use('/api/auth', authRoutes);
app.use('/api/user', userFeedRoutes);
app.use('/api/user', userProfileRoutes);
app.use('/api/user', ipTechnologiesRoutes);
app.use('/api/user', opportunityRoutes);
app.use('/api/user', fundingRoutes);
app.use('/api/user', licencifyRoutes);
app.use('/api/user', equitableRoutes);
app.use('/api/user', networkRoutes);
app.use('/api/user', savedItemRoutes);
app.use('/api/user', reportRoutes);
app.use('/api/user', notificationRoutes);
app.use('/api/user', globalFileRoutes);
app.use('/api/user', chatRoutes);
app.use('/api/user', savedSearchRoutes);
app.use('/api/user', globalSearchRoutes);
app.use('/api/askbridge', askbridgeChatRoutes);
app.use('/api/askbridge/admin', askbridgeAdminRoutes);
app.use('/api/askbridge/filters', askbridgeFiltersRoutes);
app.use('/api/askbridge/conversations', askbridgeConversationRoutes);
app.use('/api/diligence', diligenceRoutes);
app.use('/api/admin', adminReportsRoutes);
app.use('/api/admin', adminAnnouncementRoutes);
app.use('/api/user', ipClaimRoutes);
app.use('/api/user', ipSearchRoutes);
app.use('/api', landingPageRoutes);
app.use('/api/stripe', stripeRoutes);
// app.use('/api/user', postHogRoutes);
//app.use("/api/user", twilioRoutes);
//app.use("/api/user/webhooks/twilio", express.urlencoded({ extended: false }));

app.get('/api/media', authenticateToken, async (req: Request, res: Response) => {
  try {
    const { key } = req.query;

    // Validate key exists
    if (!key || typeof key !== 'string') {
      return res.status(400).json({
        success: false,
        message: 'S3 key is required and must be a string'
      });
    }

    // Validate key format
    if (key.trim().length === 0) {
      return res.status(400).json({
        success: false,
        message: 'S3 key cannot be empty'
      });
    }

    // Generate presigned URL
    const presignedUrl = await S3Service.getPresignedUrl(key);

    if (!presignedUrl) {
      return res.status(500).json({
        success: false,
        message: 'Failed to generate presigned URL'
      });
    }

    return res.status(200).json({
      success: true,
      data: {
        url: presignedUrl,
        expiresIn: 3600,
        key
      }
    });

  } catch (error: any) {
    console.error('S3 presigned URL error:', error);

    return res.status(500).json({
      success: false,
      message: error.message || 'Failed to generate download URL'
    });
  }
});

app.delete('/api/media', authenticateToken, async (req: Request, res: Response) => {
  try {
    const { key, bucketType } = req.query;

    // Validate key exists
    if (!key || typeof key !== 'string') {
      return res.status(400).json({
        success: false,
        message: 'S3 key is required and must be a string'
      });
    }

    // Validate key format
    if (key.trim().length === 0) {
      return res.status(400).json({
        success: false,
        message: 'S3 key cannot be empty'
      });
    }

    // Delete file from S3
    const deleted = await S3Service.deleteFile(key, bucketType as BucketType);

    if (!deleted.success) {
      return res.status(500).json({
        success: false,
        message: 'Failed to delete file from S3'
      });
    }

    return res.status(200).json({
      success: true,
      message: 'File deleted successfully',
      data: { key }
    });

  } catch (error: any) {
    console.error('S3 delete file error:', error);

    return res.status(500).json({
      success: false,
      message: error.message || 'Failed to delete file'
    });
  }
})

app.get('/', (req: Request, res: Response) => {
  res.json({ message: 'Welcome to ScienceBridge API' });
});

// Error handling middleware
// interface ErrorWithStack extends Error {
//   stack?: string;
// }

// app.use((err: ErrorWithStack, req: Request, res: Response, next: NextFunction) => {
//   console.error(err.stack);
//   next(err?.message);
// });


interface ErrorWithCode extends Error {
  code?: string;
  status?: number;
}

app.use((err: ErrorWithCode, _req: Request, res: Response, _next: NextFunction) => {
  console.error(err.stack);

  if (err.code === 'LIMIT_FILE_SIZE') {
    return res.status(400).json({
      success: false,
      message: 'File size exceeded. Maximum allowed size is 10 MB.',
    });
  }
  _next(err?.message);
});

export default server;