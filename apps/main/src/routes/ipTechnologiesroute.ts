import { Router } from 'express';
import { getIpById, getIpFilters, getIpTechnologies, getIpTechnologiesAdvance } from '../controllers/ipTechnologiesController';
import { authenticateToken } from '../middleware/auth';

const router = Router();
router.get("/iptechnologies",authenticateToken,getIpTechnologies);
router.get("/iptechnologies-advance",authenticateToken,getIpTechnologiesAdvance);
router.get("/iptechnologies/:id",authenticateToken,getIpById);
router.get("/iptechnologies-filters",authenticateToken,getIpFilters);
export default router