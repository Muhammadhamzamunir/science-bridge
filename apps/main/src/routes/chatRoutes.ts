import express from 'express';
import {
  createOrGetChat,
  createGroupChat,
  addMembersToGroup,
  getUserChats,
  getUserChatsEnhanced, // New enhanced function
  getChatMessages,
  sendMessage,
  editMessage,
  deleteMessage,
  markMessagesAsRead,
  toggleChatArchive,
  toggleChatStar,
  deleteChat,
  reportChat,
  createOrGetChatByEmail // New function
} from '../controllers/chatController';
import { authenticateToken } from '../middleware/auth';
import { upload } from '../middleware/upload';

const router = express.Router();

// Create or get existing chat with a user (direct chat)
router.post('/chats', authenticateToken, createOrGetChat);

// NEW: Create or get chat by email (handles both existing and non-existing users)
router.post('/chats/email', authenticateToken, createOrGetChatByEmail);

// Create group chat
router.post('/chats/group', authenticateToken, createGroupChat);

// Add members to existing group
router.post('/chats/:chatId/members', authenticateToken, addMembersToGroup);

// Get user's chats (with filtering: general, archive, starred, requests)
// You can replace getUserChats with getUserChatsEnhanced to handle temporary chats
router.get('/chats', authenticateToken, getUserChatsEnhanced);

// Get messages for a specific chat
router.get('/chats/:chatId/messages', authenticateToken, getChatMessages);

// Send a message (with file upload support)
router.post('/chats/:chatId/messages', authenticateToken, upload.single('file'), sendMessage);

// Edit a message
router.put('/messages/:messageId', authenticateToken, editMessage);

// Delete a message
router.delete('/messages/:messageId', authenticateToken, deleteMessage);

// Mark messages as read
router.put('/chats/:chatId/read', authenticateToken, markMessagesAsRead);

// Toggle chat archive status
router.put('/chats/:chatId/archive', authenticateToken, toggleChatArchive);

// Toggle chat star status
router.put('/chats/:chatId/star', authenticateToken, toggleChatStar);

// Delete entire chat
router.delete('/chats/:chatId', authenticateToken, deleteChat);

// Report a chat
router.post('/chats/:chatId/report', authenticateToken, reportChat);

export default router;