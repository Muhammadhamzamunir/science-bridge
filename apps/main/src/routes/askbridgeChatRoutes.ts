import { Router } from "express";
import {
  chatWithAskBridge,
  streamChatWithAskBridge,
  checkAskBridgeHealth,
  getAskBridgeConversationHistory,
  getUserAskBridgeConversations,
  vectorizeDocument,
} from "../controllers/askbridgeChatController";
import { authenticateToken } from "../middleware/auth";
import { upload } from "../middleware/upload";

const router = Router();

/**
 * @route POST /api/askbridge/chat
 * @desc Send a chat message to AskBridge (synchronous) with optional file upload
 * @access Private
 */
router.post(
  "/chat",
  authenticateToken,
  upload.single("file"),
  chatWithAskBridge
);

/**
 * @route POST /api/askbridge/chat/stream
 * @desc Send a chat message to AskBridge (streaming) with optional file upload
 * @access Private
 */
router.post(
  "/chat/stream",
  authenticateToken,
  upload.single("file"),
  streamChatWithAskBridge
);

/**
 * @route GET /api/askbridge/health
 * @desc Check AskBridge service health
 * @access Public
 */
router.get("/health", checkAskBridgeHealth);

/**
 * @route GET /api/askbridge/conversation/:conversation_id
 * @desc Get conversation history from AskBridge
 * @access Private
 */
router.get(
  "/conversation/:conversation_id",
  authenticateToken,
  getAskBridgeConversationHistory
);

/**
 * @route GET /api/askbridge/conversations
 * @desc Get all conversations for a user from AskBridge
 * @access Private
 */
router.get("/conversations", authenticateToken, getUserAskBridgeConversations);

// askbridge vectorization route
/**
 * @route POST /api/askbridge/vectorize/:ip_id
 * @desc Vectorize a document for AskBridge
 * @access Private
 */
router.post("/vectorize/:ip_id", authenticateToken, vectorizeDocument);

export default router;
