import { Router } from 'express';
import { 
  analyzeFilters,
  getFilterCategories,
  searchFilters,
  getPopularFilters
} from '../controllers/askbridgeFiltersController';
import { authenticateToken } from '../middleware/auth';

const router = Router();

/**
 * @route POST /api/askbridge/filters/analyze
 * @desc Analyze user query and return relevant ScienceBridge filters
 * @access Private
 */
router.post('/analyze', authenticateToken, analyzeFilters);

/**
 * @route GET /api/askbridge/filters/categories
 * @desc Get all available filter categories and their values
 * @access Public
 */
router.get('/categories', getFilterCategories);

/**
 * @route GET /api/askbridge/filters/search
 * @desc Search for specific filters based on query and category
 * @access Public
 */
router.get('/search', searchFilters);

/**
 * @route GET /api/askbridge/filters/popular
 * @desc Get most popular/commonly used filters
 * @access Public
 */
router.get('/popular', getPopularFilters);

export default router;
