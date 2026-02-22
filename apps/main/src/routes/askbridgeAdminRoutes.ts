import { Router } from 'express';
import { 
  getConversationStats,
  getTokenUsageStats,
  getUserStats,
  getSystemHealth,
  getAdminDashboard,
  getAdminSummary,
  indexSingleIp,
  clearAndRerunPipeline,
  startVectorizationJob,
  getVectorizationStatus,
  clearChromaDB,
  getChromaChunks,
  getChromaIps,
  getChunksViewer,
  listAskBridgeApis
} from '../controllers/askbridgeAdminController';
import { authenticateToken, requireAdmin } from '../middleware/auth';

const router = Router();

/**
 * @route GET /api/askbridge/admin/conversation-stats
 * @desc Get conversation statistics from AskBridge
 * @access Admin only
 */
router.get('/conversation-stats', authenticateToken, requireAdmin, getConversationStats);

/**
 * @route GET /api/askbridge/admin/token-usage
 * @desc Get OpenAI token usage statistics from AskBridge
 * @access Admin only
 */
router.get('/token-usage', authenticateToken, requireAdmin, getTokenUsageStats);

/**
 * @route GET /api/askbridge/admin/user/:user_id/stats
 * @desc Get statistics for a specific user from AskBridge
 * @access Admin only
 */
router.get('/user/:user_id/stats', authenticateToken, requireAdmin, getUserStats);

/**
 * @route GET /api/askbridge/admin/system-health
 * @desc Get system health metrics from AskBridge
 * @access Admin only
 */
router.get('/system-health', authenticateToken, requireAdmin, getSystemHealth);

/**
 * @route GET /api/askbridge/admin/dashboard
 * @desc Get comprehensive admin dashboard data from AskBridge
 * @access Admin only
 */
router.get('/dashboard', authenticateToken, requireAdmin, getAdminDashboard);

/**
 * @route GET /api/askbridge/admin/summary
 * @desc Get quick admin summary statistics
 * @access Admin only
 */
router.get('/summary', authenticateToken, requireAdmin, getAdminSummary);

/**
 * @route POST /api/askbridge/admin/pipeline/index-ip/:ip_id
 * @desc Index a single IP document into ChromaDB
 * @access Admin only
 */
router.post('/pipeline/index-ip/:ip_id', authenticateToken, requireAdmin, indexSingleIp);

/**
 * @route POST /api/askbridge/admin/pipeline/clear-and-rerun
 * @desc Clear ChromaDB and rerun pipeline
 * @access Admin only
 */
router.post('/pipeline/clear-and-rerun', authenticateToken, requireAdmin, clearAndRerunPipeline);

/**
 * @route POST /api/askbridge/admin/pipeline/vectorize
 * @desc Start non-blocking vectorization job
 * @access Admin only
 */
router.post('/pipeline/vectorize', authenticateToken, requireAdmin, startVectorizationJob);

/**
 * @route GET /api/askbridge/admin/pipeline/vectorize/status/:job_id
 * @desc Get status of vectorization job
 * @access Admin only
 */
router.get('/pipeline/vectorize/status/:job_id', authenticateToken, requireAdmin, getVectorizationStatus);

/**
 * @route DELETE /api/askbridge/admin/chromadb/clear
 * @desc Clear entire ChromaDB
 * @access Admin only
 */
router.delete('/chromadb/clear', authenticateToken, requireAdmin, clearChromaDB);

/**
 * @route GET /api/askbridge/admin/chromadb/chunks
 * @desc Get ChromaDB chunks with optional filtering
 * @access Admin only
 */
router.get('/chromadb/chunks', authenticateToken, requireAdmin, getChromaChunks);

/**
 * @route GET /api/askbridge/admin/chromadb/ips
 * @desc Get list of IPs in ChromaDB
 * @access Admin only
 */
router.get('/chromadb/ips', authenticateToken, requireAdmin, getChromaIps);

/**
 * @route GET /api/askbridge/admin/chromadb/chunks/viewer
 * @desc Proxy the ChromaDB chunks viewer HTML
 * @access Admin only
 */
router.get('/chromadb/chunks/viewer', authenticateToken, requireAdmin, getChunksViewer);

/**
 * @route GET /api/askbridge/admin/endpoints
 * @desc List all AskBridge-related APIs exposed via the Node app and service
 * @access Admin only
 */
router.get('/endpoints', authenticateToken, requireAdmin, listAskBridgeApis);

export default router;
