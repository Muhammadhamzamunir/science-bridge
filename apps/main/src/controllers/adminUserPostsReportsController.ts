import { Request, Response } from 'express';
import { Report } from '../models/report';
import { UserFeed } from '../models/userFeedModel'; 
import { User } from '../models/userModel';

export const getUserPostsReports = async (req: Request, res: Response) => {
    try {
        const page = Math.max(parseInt(String(req.query.page ?? 1), 10) || 1, 1);
        const rawLimit = Number(req.query.limit);
        const limit = Number.isFinite(rawLimit) ? Math.min(Math.max(rawLimit, 1), 100) : 10;
        const skip = (page - 1) * limit;

        const [reports, total] = await Promise.all([
            Report.find({ targetType: 'post' })
                .populate('reporter', 'name email')
                .populate({path: 'targetId',populate: { path: 'author',select: 'name email avatar role createdAt', }})
                .sort({ createdAt: -1 })
                .skip(skip)
                .limit(limit),
            Report.countDocuments({ targetType: 'post' })
        ]);

        res.json({ 
            success: true, 
            data: {
                reports,
                page,
                limit,
                total,
                totalPages: Math.ceil(total / limit),
                hasNext: skip + reports.length < total,
                hasPrev: page > 1,
            }
        });
    } catch (error) {
        res.status(500).json({ 
            success: false, 
            message: 'Retrieval Failed-Unable to load user posts reports, please try again.', 
            error 
        });
    }
}
export const deleteUserPostReport = async (req: Request, res: Response) => {
    try {
        const { postId } = req.params;

        if (!postId) {
            return res.status(400).json({
                success: false,
                message: 'Post not found-Post ID is required'
            });
        }

        const post = await UserFeed.findByIdAndUpdate(
            postId,
            { isDeleted: true },
            { new: true }
        );

        if (!post) {
            return res.status(404).json({
                success: false,
                message: 'Post not found-the requested post doesn\'t exist.'
            });
        }

        res.json({
            success: true,
            message: 'Post deleted-requested by admin'
        });
    } catch (error) {
        res.status(500).json({
            success: false,
            message: 'Failed to delete post-please try again',
            error
        });
    }
}
