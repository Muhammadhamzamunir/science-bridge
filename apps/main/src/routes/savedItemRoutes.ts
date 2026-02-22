import { Router } from 'express';
import { authenticateToken } from '../middleware/auth';
import { getSavedItems,  toggleSaveItem } from '../controllers/savedItemController';

const router = Router();

router.use(authenticateToken);
router.post('/saved-items/toggle',toggleSaveItem)
router.get('/saved-items',getSavedItems)

export default router;
