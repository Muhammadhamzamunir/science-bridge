import { Router } from 'express';
import { authViaDiligenceBridge, streamDiligenceJob, listDiligenceReports } from '../controllers/diligenceBridgeProxyController';
import { authenticateToken } from '../middleware/auth';

const router = Router();

// All routes in this router require authentication
router.use(authenticateToken);

router.post('/generate', authViaDiligenceBridge);

// Stream job status/result from Python backend
router.get('/:jobId/stream', streamDiligenceJob);

// List all diligence reports for the authenticated user (optional IpId filter via query)
router.get('/reports', listDiligenceReports);



export default router;
