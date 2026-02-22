import { Router } from 'express';
import { authenticateToken } from '../middleware/auth';
import { createOpportunity, deleteOpportunity, getOpportunities, updateOpportunity } from '../controllers/opportunityController';
import { upload } from '../middleware/upload';
import { applyForOpportunity, getApplicationsForOpportunity, getUserOpportunityApplications } from '../controllers/opportunityApplicationController';

const router = Router();
router.use(authenticateToken)

router.get("/opportunity",getOpportunities);
router.post("/opportunity",createOpportunity);
router.put("/opportunity/:opportunityId",updateOpportunity);
router.delete("/opportunity/:id",deleteOpportunity);

router.post("/opportunity/:id/apply",upload.single('file'),applyForOpportunity);
router.get("/opportunity/:id/applications",getApplicationsForOpportunity);
router.get("/opportunity/applications/me",getUserOpportunityApplications);
export default router