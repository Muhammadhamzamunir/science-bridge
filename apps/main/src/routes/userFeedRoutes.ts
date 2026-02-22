import { Router } from 'express';
import { createUserFeed, getUserFeeds, updateUserFeed, deleteUserFeed,getAllUserFeeds, likeUnlikePost, getUserFeedById, sharePost } from '../controllers/userFeedController';
import { authenticateToken } from '../middleware/auth';
import { createUserComment, deleteComment, getPostComments } from '../controllers/userCommentController';
import { upload } from '../middleware/upload';

const router = Router();

// Protected routes (require authentication)
router.post('/feeds', authenticateToken,upload.single('image'), createUserFeed);
router.get("/feeds/me", authenticateToken, getUserFeeds);
router.get("/feeds/id/:id", authenticateToken, getUserFeedById);
router.put("/feeds/:id", authenticateToken, updateUserFeed);
router.delete("/feeds/:id", authenticateToken, deleteUserFeed);
router.post("/feeds/comments", authenticateToken, createUserComment);
router.get("/feeds/:id/comments", authenticateToken, getPostComments);
router.get("/feeds/all",authenticateToken,getAllUserFeeds);
router.get("/feeds/:id/like",authenticateToken,likeUnlikePost);
router.delete("/feeds/comments/:id",authenticateToken,deleteComment);


router.post("/feeds/share/:postId", authenticateToken, sharePost);

//getUserComment
// get User Feed add limit

export default router;
