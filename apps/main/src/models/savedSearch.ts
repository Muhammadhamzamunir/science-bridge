import { model, Document, Types } from "mongoose";
import { savedSearchSchema } from "../schemas/savedSearchSchema";

export interface ISavedSearch extends Document {
 userId: Types.ObjectId;
  label: string;
  
  // change from string[] to object
  filters: Record<string, any>; 
  // OR if you know the exact structure of filters, define it properly:
  // filters: {
  //   category?: string[];
  //   priceRange?: { min: number; max: number };
  //   location?: string;
  //   [key: string]: any;
  // };

  notify: {
    enabled: boolean;
    scope: "in_app" | "in_app_and_email";
    cadence: "daily" | "weekly" | "monthly";
  };

  timeline?: {
    from?: Date;
    to?: Date;
  };

  createdAt: Date;
  updatedAt: Date;
}

// Export model
export const SavedSearch = model<ISavedSearch>(
  "SavedSearch",
  savedSearchSchema
);
