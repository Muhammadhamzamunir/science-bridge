import express from "express";
import {
  createSavedSearch,
  getSavedSearches,
  getSavedSearchById,
  updateSavedSearch,
  deleteSavedSearch,
} from "../controllers/savedSearchController";
import { authenticateToken } from "../middleware/auth";

const router = express.Router();
router.use(authenticateToken);

router.post("/saved-search", createSavedSearch);            
router.get("/saved-search", getSavedSearches);            
router.get("/saved-search/:id", getSavedSearchById);        
router.patch("/saved-search/:id", updateSavedSearch);      
router.delete("/saved-search/:id", deleteSavedSearch);

export default router;
