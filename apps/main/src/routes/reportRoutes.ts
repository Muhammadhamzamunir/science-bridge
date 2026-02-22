import { Router } from "express";
import { authenticateToken } from "../middleware/auth";
import { createReport, getReportById, getReports, updateReportStatus } from "../controllers/reportController";

const router = Router();
router.use(authenticateToken);

router.post('/report', createReport);
router.get('/report',  getReports);
router.get('/report/:id',  getReportById);
router.patch('/report/:id/status', updateReportStatus);

export default router;