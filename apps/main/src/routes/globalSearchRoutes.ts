import { Router } from 'express';
import { authenticateToken } from '../middleware/auth';
import { globalSearch } from '../controllers/globalSearchController';


const router = Router();
router.use(authenticateToken)

router.get("/global-search",globalSearch);
export default router