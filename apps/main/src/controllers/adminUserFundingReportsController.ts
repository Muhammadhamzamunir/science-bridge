import { Request, Response } from "express";
import { Report } from "../models/report";
import Funding from "../models/funding";

export const getUserFundingReports = async (req: Request, res: Response) => {
  try {
    const page = Math.max(parseInt(String(req.query.page ?? 1), 10) || 1, 1);
    const rawLimit = Number(req.query.limit);
    const limit = Number.isFinite(rawLimit)
      ? Math.min(Math.max(rawLimit, 1), 100)
      : 10;
    const skip = (page - 1) * limit;

    const [reports, total] = await Promise.all([
      Report.find({ targetType: "funding" })
        .populate("reporter", "name email")
        .populate({path: 'targetId',populate: { path: 'user',select: 'name email avatar role createdAt', }})
        .sort({ createdAt: -1 })
        .skip(skip)
        .limit(limit),
      Report.countDocuments({ targetType: "funding" }),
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
        "Retrieval Failed-Unable to load user funding reports, please try again.",
      error,
    });
  }
};

export const deleteUserFundingReport = async (req: Request, res: Response) => {
  try {
    const { id } = req.params;
    if (!id) {
      return res.status(400).json({
        success: false,
        message: "Funding not found-Funding ID is required",
      });
    }
    const funding = await Funding.findByIdAndUpdate(
      id,
      { isDeleted: true },
      { new: true }
    );
    if (!funding) {
      return res.status(404).json({
        success: false,
        message: "Funding not found-the requested funding doesn't exist.",
      });
    }
    res.json({
      success: true,
      message: "Funding deleted-requested by admin",
    });
  } catch (error) {
    res
      .status(500)
      .json({
        success: false,
        message: "Failed-Unable to delete funding",
        error,
      });
  }
};
