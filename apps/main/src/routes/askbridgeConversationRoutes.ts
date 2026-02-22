import { Router } from "express";
import {
    editConversationName,
    getConversations,
    deleteConversation,
} from "../controllers/AskBridgeConversationController";
import { authenticateToken } from "../middleware/auth";

const router = Router();

/**
 * @route POST /api/askbridge/conversations/edit
 * @desc Edit AskBridge conversation name
 * @access Private
 */
router.post("/edit", authenticateToken, editConversationName);

/**
 * @route GET /api/askbridge/conversations/list
 * @desc Get all AskBridge conversations (from local metadata)
 * @access Private
 */
router.get("/list", authenticateToken, getConversations);

/**
 * @route DELETE /api/askbridge/conversations/:conversation_id
 * @desc Delete an AskBridge conversation
 * @access Private
 */
router.delete("/:conversation_id", authenticateToken, deleteConversation);

export default router;
