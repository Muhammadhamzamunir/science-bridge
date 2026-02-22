import { Router } from "express";
import { authenticateToken } from "../middleware/auth";
import { createFollower, getMyFollowersAndFollowing, getSuggestedUsers, getUsersFollowersDetails, unfollow } from "../controllers/networkController";

const router = Router();
router.post('/follow', authenticateToken,createFollower );
router.post('/unfollow', authenticateToken, unfollow);
router.get('/network/list', authenticateToken, getMyFollowersAndFollowing);
router.get('/network/suggestions', authenticateToken, getSuggestedUsers);


router.post('/network/details', authenticateToken, getUsersFollowersDetails);

export default router;