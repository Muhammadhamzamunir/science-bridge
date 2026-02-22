// routes/posthogRoutes.ts
import express from 'express';
import {
  createProfileViewImpression,
  createPostViewImpression,
  createSearchImpressions,
  getUserDashboardAnalytics,
  createSearchIPTechnologiesImpression,
} from '../controllers/postHogController';
import { authenticateToken } from '../middleware/auth';


// for anonymous profile views, DO NOT apply mandatory auth on the capture route.
const router = express.Router();
router.use(authenticateToken)
// capture events
router.post('/posthog/profile-view/:userId', createProfileViewImpression);
router.post('/posthog/post-view', createPostViewImpression);
router.post('/posthog/search-impressions', createSearchImpressions);
router.post('/posthog/search-ip-technologies-impressions', createSearchIPTechnologiesImpression);
// query analytics for a user (for the dashboard cards)
router.get('/posthog/dashboard', getUserDashboardAnalytics);

export default router;
