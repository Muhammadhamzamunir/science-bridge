import { Router } from 'express';
import {
  getTiers,
  createSubscriptionCheckout,
  cancelSubscription,
  resumeSubscription,
  getMySubscription,
  adminListSubscriptions
} from '../controllers/stripeController';
import { authenticateToken, requireAdmin } from '../middleware/auth';

const router = Router();

router.get('/tiers', getTiers);

router.use(authenticateToken);

router.get('/subscriptions/me', getMySubscription);
router.post('/subscriptions', createSubscriptionCheckout);
router.post('/subscriptions/cancel', cancelSubscription);
router.post('/subscriptions/resume', resumeSubscription);
router.get('/admin/subscriptions', requireAdmin, adminListSubscriptions);

export default router;
