import { Request, Response } from 'express';
import { Report } from '../models/report';

export const getUserChatsReports = async (req: Request, res: Response) => {
    try {
        const page = Math.max(parseInt(String(req.query.page ?? 1), 10) || 1, 1);
        const rawLimit = Number(req.query.limit);
        const limit = Number.isFinite(rawLimit) ? Math.min(Math.max(rawLimit, 1), 100) : 10;
        const skip = (page - 1) * limit;

        const [reports, total] = await Promise.all([
            Report.find({ targetType: 'chat' })
                .populate('reporter', 'name email')
                .sort({ createdAt: -1 })
                .skip(skip)
                .limit(limit),
            Report.countDocuments({ targetType: 'chat' })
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
            message: 'Retrieval Failed-Unable to load user chats reports, please try again.', 
            error 
        });
    }
}

