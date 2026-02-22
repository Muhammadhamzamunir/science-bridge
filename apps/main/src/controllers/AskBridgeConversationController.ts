import { Request, Response } from 'express';
import axios from 'axios';
import { ASKBRIDGE_CONFIG } from '../config/askbridge';
import { AskBridgeConversation } from '../models/AskBridgeConversation';

/**
 * Edit AskBridge conversation name
 */
export const editConversationName = async (req: Request, res: Response) => {
    try {
        const { conversation_id, name } = req.body;

        if (!req.user) {
            return res.status(401).json({
                success: false,
                error: 'Authentication required'
            });
        }

        if (!conversation_id || !name) {
            return res.status(400).json({
                success: false,
                error: 'Conversation ID and name are required'
            });
        }

        const userId = req.user.userId;

        const conversation = await AskBridgeConversation.findOneAndUpdate(
            { conversation_id, user_id: userId },
            { name },
            { new: true, upsert: true } // Create if doesn't exist
        );

        res.json({
            success: true,
            message: 'Conversation name updated successfully',
            data: conversation
        });

    } catch (error) {
        console.error('Edit conversation name error:', error);
        res.status(500).json({
            success: false,
            error: 'Failed to update conversation name',
            details: error instanceof Error ? error.message : 'Unknown error'
        });
    }
};

/**
 * Get all AskBridge conversations for a user
 */
export const getConversations = async (req: Request, res: Response) => {
    try {
        if (!req.user) {
            return res.status(401).json({
                success: false,
                error: 'Authentication required'
            });
        }

        const userId = req.user.userId;

        const conversations = await AskBridgeConversation.find({ user_id: userId })
            .sort({ updated_at: -1 });

        res.json({
            success: true,
            data: conversations
        });

    } catch (error) {
        console.error('Get conversations error:', error);
        res.status(500).json({
            success: false,
            error: 'Failed to retrieve conversations',
            details: error instanceof Error ? error.message : 'Unknown error'
        });
    }
};

/**
 * Delete an AskBridge conversation
 */
export const deleteConversation = async (req: Request, res: Response) => {
    try {
        const { conversation_id } = req.params;

        if (!req.user) {
            return res.status(401).json({
                success: false,
                error: 'Authentication required'
            });
        }

        if (!conversation_id) {
            return res.status(400).json({
                success: false,
                error: 'Conversation ID is required'
            });
        }

        const userId = req.user.userId;

        // Delete from local metadata table
        await AskBridgeConversation.findOneAndDelete({
            conversation_id,
            user_id: userId
        });

        // Optional: Also notify AskBridge service to delete/archive messages
        try {
            await axios.delete(`${ASKBRIDGE_CONFIG.BASE_URL}/conversation/${conversation_id}`, {
                params: { user_id: userId },
                timeout: 5000
            });
        } catch (proxyError) {
            // Log but don't fail if the proxy delete fails (it might not be implemented yet)
            console.warn('Failed to delete conversation on AskBridge service:', proxyError instanceof Error ? proxyError.message : 'Unknown error');
        }

        res.json({
            success: true,
            message: 'Conversation deleted successfully'
        });

    } catch (error) {
        console.error('Delete conversation error:', error);
        res.status(500).json({
            success: false,
            error: 'Failed to delete conversation',
            details: error instanceof Error ? error.message : 'Unknown error'
        });
    }
};
