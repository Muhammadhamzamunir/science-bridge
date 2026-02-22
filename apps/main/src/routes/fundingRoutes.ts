import { Router } from 'express';
import { authenticateToken } from '../middleware/auth';
import { createFunding, deleteFunding, getFundings, updateFunding } from '../controllers/fundingController';
import { applyForFunding, getApplicationsForFunding, getUserFundingApplications } from '../controllers/fundingApplicationController';
import { upload } from '../middleware/upload';

const router = Router();
router.use(authenticateToken)

router.get("/funding",getFundings);
router.post("/funding",createFunding);
router.put("/funding/:fundingId",updateFunding);
router.delete("/funding/:id",deleteFunding);

router.post("/funding/:id/apply",upload.single('file'),applyForFunding);
router.get("/funding/:id/applications",getApplicationsForFunding);
router.get("/funding/applications/me",getUserFundingApplications);
export default router