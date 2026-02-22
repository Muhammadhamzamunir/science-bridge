import { Request, Response } from 'express';
import { Report } from '../models/report';
import { User } from '../models/userModel';

export const getUserReports = async (req: Request, res: Response) => {
    try {
        const page = Math.max(parseInt(String(req.query.page ?? 1), 10) || 1, 1);
        const rawLimit = Number(req.query.limit);
        const limit = Number.isFinite(rawLimit) ? Math.min(Math.max(rawLimit, 1), 100) : 10;
        const skip = (page - 1) * limit;

        const [reports, total] = await Promise.all([
            Report.find({ targetType: 'user' })
                .populate('reporter', 'name email')
                .populate('targetId','name email role avatar createdAt')
                .sort({ createdAt: -1 })
                .skip(skip)
                .limit(limit),
            Report.countDocuments({ targetType: 'user' })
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
            message: 'Retrieval Failed-Unable to load user reports, please try again.', 
            error 
        });
    }
}

export const deleteUser = async (req: Request, res: Response) => {
    try {
        const { userId } = req.params;

        if (!userId) {
            return res.status(400).json({
                success: false,
                message: 'User ID is required'
            });
        }

        const user = await User.findByIdAndUpdate(
            userId,
            { isDeleted: true },
            { new: true }
        );

        if (!user) {
            return res.status(404).json({
                success: false,
                message: 'User not found'
            });
        }

        res.json({
            success: true,
            message: 'User deleted-requested by admin'
        });
    } catch (error) {
        res.status(500).json({
            success: false,
            message: 'Failed to delete user',
            error
        });
    }
};

export const disableUser = async (req: Request, res: Response) => {
    try {
        const { userId } = req.params;

        if (!userId) {
            return res.status(400).json({
                success: false,
                message: 'User ID is required'
            });
        }

        const user = await User.findByIdAndUpdate(
            userId,
            { isDisabled: true },
            { new: true }
        );

        if (!user) {
            return res.status(404).json({
                success: false,
                message: 'User not found'
            });
        }

        res.json({
            success: true,
            message: 'User disabled-requested by admin'
        });
    } catch (error) {
        res.status(500).json({
            success: false,
            message: 'Failed to disable user',
            error
        });
    }
};


export const resolveReport = async (req: Request, res: Response) => {
    try {
        const { reportId } = req.params;

        if (!reportId) {
            return res.status(400).json({
                success: false,
                message: 'Report ID is required'
            });
        }

        const report = await Report.findByIdAndUpdate(
            reportId,
            { 
                isResolved: true,
                status: 'resolved'
            },
            { new: true }
        );

        if (!report) {
            return res.status(404).json({
                success: false,
                message: 'Report not found'
            });
        }

        res.json({
            success: true,
            message: 'Report resolved-requested by admin'
        });
    } catch (error) {
        res.status(500).json({
            success: false,
            message: 'Failed to resolve report',
            error
        });
    }
};

