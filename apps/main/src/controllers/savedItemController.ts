import { Request, Response } from "express";
import { SavedItem } from "../models/savedItem";
import { IPTechnology } from "../schemas/ipTechnologies";
import Opportunity from "../models/opportunity";
import { UserFeed } from "../models/userFeedModel";
import Funding from "../models/funding";

export const toggleSaveItem = async (req: any, res: Response) => {
  try {
    const { itemId, module } = req.body;
    const userId = req.user?.userId;

    // Check if already saved
    const existing = await SavedItem.findOne({ userId, itemId, module });

    if (existing) {
      await SavedItem.findByIdAndDelete(existing._id);
      return res.status(200).json({ success: true, unsaved: true, message: "Item Removed-This item has been removed from your saved list.", id: existing._id });
    }

    const saved = await SavedItem.create({ userId, itemId, module });
    res.status(200).json({ success: true, saved: true, message: "Item Saved-Added to your saved list.", data: saved });
  } catch (error) {
    res.status(500).json({ success: false, message: "Failed to Save-Something went wrong, please try again.", error });
  }
};


export const getSavedItems = async (req: any, res: Response) => {
  try {
     const userId = req.user?.userId;
    const savedItems = await SavedItem.find({ userId });

    // Initialize grouped structure
    const result = {
      fundings: [] as any[],
      ips: [] as any[],
      posts: [] as any[],
      opportunities: [] as any[],
    };

    // Populate manually per module
    for (const item of savedItems) {
      switch (item.module) {
        case "funding": {
          const doc = await Funding.findById(item.itemId).populate("user", "name role avatar headline");
          if (doc) result.fundings.push({ ...doc.toObject() });
          break;
        }
        case "ips": {
          const doc = await IPTechnology.findById(item.itemId);
          if (doc) result.ips.push({ ...doc.toObject() });
          break;
        }
        case "post": {
          const doc = await UserFeed.findById(item.itemId).populate("author", "name role avatar headline");
          if (doc) result.posts.push({ ...doc.toObject() });
          break;
        }
        case "opportunity": {
          const doc = await Opportunity.findById(item.itemId).populate("user", "name role avatar headline");
          if (doc) result.opportunities.push({ ...doc.toObject() });
          break;
        }
      }
    }

    res.status(200).json({ success: true, data: result });
  } catch (error) {
    res.status(500).json({ success: false, message: "Failed to Load-Unable to fetch saved items, please try again.", error });
  }
};
