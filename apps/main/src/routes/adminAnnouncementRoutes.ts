import { Router } from 'express';
import { authenticateToken, requireAdmin } from '../middleware/auth';
import { upload } from '../middleware/upload';
import { createAdminAnnouncement, getAdminAnnouncementById, getAdminAnnouncements } from '../controllers/adminAnnouncementsController';

const router = Router();
router.use(authenticateToken);
router.use(requireAdmin);
router.get('/announcements', getAdminAnnouncements);
router.post('/announcements', upload.array('attachments', 10), createAdminAnnouncement);
router.get('/announcements/:id', getAdminAnnouncementById);
export default router;

