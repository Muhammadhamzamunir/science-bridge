// controllers/reportController.ts
import { Request, Response } from "express";
import { Types } from "mongoose";
import { Report } from "../models/report";
import { createNotification } from "../utils/notification";

// Create a new report
export const createReport = async (req: any, res: Response) => {
  try {
    const { targetType, targetId, reason, details } = req.body;
    const reporterId = req.user?.userId;

    if (!targetType || !targetId || !reason) {
      return res.status(400).json({ success: false, message: "Missing Fields-Target type, ID, and reason are required." });
    }

    const report = new Report({
      reporter: new Types.ObjectId(reporterId),
      targetType,
      targetId: new Types.ObjectId(targetId),
      reason,
      details,
    });

    await report.save();
    const message = `Your report claim has been received by our team. We will get back to you.`;
    await createNotification(message, {
      userId: reporterId,   
      sender: reporterId,      
      isSystem: false,
      metadata: {
        type: "report:received",
        reportId: report?._id,
        targetType,
        targetId: targetId,
        reason: report.reason,
        status: report.status, 
        reportedAt: report.createdAt,
      },
    });
    res.status(201).json({ success: true,message:`Report Submitted-Your ${targetType} report has been successfully submitted.`, data: report });
  } catch (err: any) {
    res.status(500).json({ success: false, message: err.message });
  }
};

// Get all reports (with optional filters)
export const getReports = async (req: Request, res: Response) => {
  try {
    const filter: any = {};
    if (req.query.targetType) filter.targetType = req.query.targetType;
    if (req.query.status) filter.status = req.query.status;

    const reports = await Report.find(filter)
      .populate("reporter", "name email")
      .sort({ createdAt: -1 });

    res.json({ success: true, data: reports });
  } catch (err: any) {
    res.status(500).json({ success: false, message: err.message });
  }
};

// Get a single report by ID
export const getReportById = async (req: Request, res: Response) => {
  try {
    const report = await Report.findById(req.params.id).populate("reporter", "name email");
    if (!report) {
      return res.status(404).json({ success: false, message: "Report not found" });
    }
    res.json({ success: true, data: report });
  } catch (err: any) {
    res.status(500).json({ success: false, message: err.message });
  }
};

// Update report status (admin/moderator)
export const updateReportStatus = async (req: Request, res: Response) => {
  try {
    const { status } = req.body;
    if (!["pending", "reviewed", "resolved"].includes(status)) {
      return res.status(400).json({ success: false, message: "Invalid status" });
    }

    const report = await Report.findByIdAndUpdate(
      req.params.id,
      { status },
      { new: true }
    );

    if (!report) {
      return res.status(404).json({ success: false, message: "Report not found" });
    }

    res.json({ success: true, data: report });
  } catch (err: any) {
    res.status(500).json({ success: false, message: err.message });
  }
};
