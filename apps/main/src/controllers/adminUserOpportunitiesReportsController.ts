import { Request, Response } from 'express';
import { Report } from '../models/report';
import Opportunity from '../models/opportunity';

export const getUserOpportunitiesReports = async (req: Request, res: Response) => {
    try {
        const page = Math.max(parseInt(String(req.query.page ?? 1), 10) || 1, 1);
        const rawLimit = Number(req.query.limit);
        const limit = Number.isFinite(rawLimit)
          ? Math.min(Math.max(rawLimit, 1), 100)
          : 10;
        const skip = (page - 1) * limit;
    
        const [reports, total] = await Promise.all([
          Report.find({ targetType: "opportunity" })
            .populate("reporter", "name email")
            .populate({path: 'targetId',populate: { path: 'user',select: 'name email avatar role createdAt', }})
            .sort({ createdAt: -1 })
            .skip(skip)
            .limit(limit),
          Report.countDocuments({ targetType: "opportunity" }),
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
          },
        });
      } catch (error) {
        res.status(500).json({
          success: false,
          message:
            "Retrieval Failed-Unable to load user opportunities reports, please try again.",
          error,
        });
      }
}

export const deleteUserOpportunityReport = async (req: Request, res: Response) => {
    try {
        const { opportunityId } = req.params;

        if (!opportunityId) {
            return res.status(400).json({
                success: false,
                message: 'Opportunity not found-Opportunity ID is required'
            });
        }

        const opportunity = await Opportunity.findByIdAndUpdate(
            opportunityId,
            { isDeleted: true },
            { new: true }
        );

        if (!opportunity) {
            return res.status(404).json({
                success: false,
                message: 'Opportunity not found-the requested opportunity doesn\'t exist.'
            });
        }

        res.json({
            success: true,
            message: 'Opportunity deleted-requested by admin'
        });
    } catch (error) {
        res.status(500).json({
            success: false,
            message: 'Failed to delete opportunity-please try again',
            error
        });
    }
}