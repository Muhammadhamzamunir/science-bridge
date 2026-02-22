import { Request, Response } from "express";
import { Types } from "mongoose";
import { SavedSearch } from "../models/savedSearch";


export const createSavedSearch = async (req: any, res: Response) => {
  try {
    const { label, filters = {}, notify, timeline } = req.body;
    const userId = req.user?.userId;

    if (!userId) {
      return res.status(401).json({ success: false, message: "Unauthorized" });
    }

    if (!label || !label.trim()) {
      return res.status(400).json({ success: false, message: "Label is required" });
    }

    const searchData = {
      userId,
      label: label.trim(),
      filters,
      notify,
      timeline,
    };

    const newSavedSearch = await SavedSearch.create(searchData);

    return res.status(201).json({
      success: true,
      message: "Saved search created successfully",
      data: newSavedSearch,
    });
  } catch (error: any) {
    if (error.code === 11000) {
      return res.status(400).json({
        success: false,
        message: "You already have a saved search with this label",
      });
    }

    return res.status(500).json({
      success: false,
      message: "Error creating saved search",
      error: error.message || error,
    });
  }
};



export const getSavedSearches = async (req: any, res: Response) => {
  try {
    const userId = req.user?.userId;

    const searches = await SavedSearch.find({ userId })
      .sort({ createdAt: -1 });

    return res.status(200).json({
      success: true,
      message:'',
      searches,
    });
  } catch (error) {
    res.status(500).json({
      success: false,
      message: "Error fetching saved searches",
      error,
    });
  }
};

export const getSavedSearchById = async (req: any, res: Response) => {
  try {
    const { id } = req.params;
    const userId = req.user?.userId;

    if (!id || !Types.ObjectId.isValid(id)) {
      return res.status(400).json({ success: false, message: "Invalid saved search id" });
    }

    const search = await SavedSearch.findOne({ _id: id, userId });

    if (!search) {
      return res.status(404).json({ success: false, message: "Saved search not found" });
    }

    return res.status(200).json({
      success: true,
      data: search,
    });
  } catch (error) {
    res.status(500).json({
      success: false,
      message: "Error fetching saved search",
      error,
    });
  }
};
export const updateSavedSearch = async (req: any, res: Response) => {
  try {
    const { id } = req.params;
    const userId = req.user?.userId;

    const { label, filters, notify, timeline } = req.body;

    const update: any = {};
    if (label !== undefined) update.label = String(label).trim();
    if (filters !== undefined) update.filters = filters;
    if (notify !== undefined) update.notify = notify;
    if (timeline !== undefined) update.timeline = timeline;

    const updated = await SavedSearch.findOneAndUpdate(
      { _id: id, userId },
      update,
      { new: true, runValidators: true }
    );

    if (!updated) {
      return res.status(404).json({ success: false, message: "Saved search not found" });
    }

    return res.status(200).json({
      success: true,
      message: "Saved search updated successfully",
      data: updated,
    });
  } catch (error: any) {
    if (error.code === 11000) {
      return res.status(400).json({
        success: false,
        message: "You already have a saved search with this label",
      });
    }
    res.status(500).json({ success: false, message: "Error updating saved search", error });
  }
};
export const deleteSavedSearch = async (req: any, res: Response) => {
  try {
    const { id } = req.params;
    const userId = req.user?.userId;

    const deleted = await SavedSearch.findOneAndDelete({ _id: id, userId });

    if (!deleted) {
      return res.status(404).json({ success: false, message: "Saved search not found" });
    }

    return res.status(200).json({
      success: true,
      message: "Saved search deleted successfully",
      data: deleted,
    });
  } catch (error) {
    res.status(500).json({ success: false, message: "Error deleting saved search", error });
  }
};

