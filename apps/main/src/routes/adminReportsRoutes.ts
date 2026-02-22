import { Router } from 'express';
import { authenticateToken, requireAdmin } from '../middleware/auth';
import { getUserReports, deleteUser, disableUser, resolveReport } from '../controllers/adminUserReportsController';
import { getUserPostsReports, deleteUserPostReport } from '../controllers/adminUserPostsReportsController';
import { getUserChatsReports } from '../controllers/adminUserChatsReportsController';
import { getUserOpportunitiesReports, deleteUserOpportunityReport } from '../controllers/adminUserOpportunitiesReportsController';
import { getUserFundingReports, deleteUserFundingReport } from '../controllers/adminUserFundingReportsController';
import { getUserCommentsReports, deleteUserCommentsReport } from '../controllers/adminUserCommentsReportsController';
const router = Router();
router.use(authenticateToken);
router.use(requireAdmin);

router.get('/reports', getUserReports);
router.patch('/user/:userId', deleteUser);
router.patch('/user/:userId/disable', disableUser);
router.patch('/report/:reportId/resolve', resolveReport);
router.get('/posts-reports', getUserPostsReports);
router.patch('/posts-reports/:postId', deleteUserPostReport);
router.get('/chats-reports', getUserChatsReports);
router.get('/funding-reports', getUserFundingReports);
router.patch('/funding-reports/:fundingId', deleteUserFundingReport);
router.get('/opportunities-reports', getUserOpportunitiesReports);
router.patch('/opportunities-reports/:opportunityId', deleteUserOpportunityReport);
router.get('/comments-reports', getUserCommentsReports);
router.patch('/comments-reports/:commentsId', deleteUserCommentsReport);
export default router;

