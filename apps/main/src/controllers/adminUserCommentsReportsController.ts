import { Request, Response } from "express";
import { Report } from "../models/report";
import { UserComment } from "../models/userCommentModel";

export const getUserCommentsReports = async (req: Request, res: Response) => {
    try {
        const page = Math.max(parseInt(String(req.query.page ?? 1), 10) || 1, 1);
        const rawLimit = Number(req.query.limit);
        const limit = Number.isFinite(rawLimit) ? Math.min(Math.max(rawLimit, 1), 100) : 10;
        const skip = (page - 1) * limit;

        const [reports, total] = await Promise.all([
            Report.find({ targetType: 'comment' })
                .populate('reporter', 'name email')
                .sort({ createdAt: -1 })
                .skip(skip)
                .limit(limit),
            Report.countDocuments({ targetType: 'comment' })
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
            message: 'Retrieval Failed-Unable to load user comments reports, please try again.', 
            error 
        });
    }
}

export const deleteUserCommentsReport = async (req: Request, res: Response) => {
    try {
        const { id } = req.params;
        if (!id) {
          return res.status(400).json({
            success: false,
            message: "Comments not found-Comments ID is required",
          });
        }
        const comments = await UserComment.findByIdAndUpdate(
          id,
          { isDeleted: true },
          { new: true }
        );
        if (!comments) {
          return res.status(404).json({
            success: false,
            message: "Comments not found-the requested Comments doesn't exist.",
          });
        }
        res.json({
          success: true,
          message: "Comments deleted-requested by admin",
        });
      } catch (error) {
        res
          .status(500)
          .json({
            success: false,
            message: "Failed-Unable to delete Comments",
            error,
          });
      }
}