import { Router } from "express";
import {
  getNotifications,
  markAsRead,
  markAllAsRead,
  blockUserNotifications,
  unblockUserNotifications
} from "../controllers/notificationController";
import { authenticateToken } from "../middleware/auth";

const router = Router();

router.use(authenticateToken)

router.get("/notification", getNotifications);
router.patch("/notification/read/:id", markAsRead);              
router.patch("/notification/read-all", markAllAsRead);
router.post("/notification/blocks/:blockedUserId", blockUserNotifications); 
router.delete("/notification/blocks/:blockedUserId", unblockUserNotifications); 



export default router;
