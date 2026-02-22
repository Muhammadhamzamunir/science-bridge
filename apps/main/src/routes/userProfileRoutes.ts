import { Router } from "express";
import { authenticateToken } from "../middleware/auth";
import { upload } from "../middleware/upload";
import { addItem, deleteItem, editItem, getOtherUserProfile, getPreference, getUserProfile, patchOrCreateProfile, updateCoverPicture, updateGeneralInfo, updatePreferences } from "../controllers/userProfileController";
import { getUserFeeds } from "../controllers/userFeedController";
import { extractProfileData } from "../controllers/profileExtractorController";

const router = Router();

router.use(authenticateToken);
router.get("/profile", getUserProfile);
router.get("/profile/id/:id", getOtherUserProfile);
router.put("/profile/general", upload.single("profilePicture"), updateGeneralInfo);
router.put("/profile/cover-picture", upload.single("coverPicture"), updateCoverPicture);
// Static onboarding routes should come BEFORE dynamic ":type" routes to avoid collisions
router.post('/profile/extract', extractProfileData);
router.patch('/profile/update', upload.any(), patchOrCreateProfile);

// Dynamic item routes
router.post("/profile/:type", upload.single("logo"), addItem);
router.put("/profile/edit/:type/:itemId", upload.single("logo"), editItem);
router.delete("/profile/:type/:itemId", deleteItem);
// get feeds
router.get("/profile/posts", getUserFeeds);

router.put("/profile-preference/update", updatePreferences);
router.get("/profile/preference", getPreference);



export default router;