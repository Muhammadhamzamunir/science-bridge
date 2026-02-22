import { Router } from "express";
import { searchIPTechnologies } from "../controllers/ipSearchController";
import { authenticateToken } from "../middleware/auth";

const router = Router();

router.use(authenticateToken);

// Search routes
router.get("/ip-search", searchIPTechnologies);

export default router;