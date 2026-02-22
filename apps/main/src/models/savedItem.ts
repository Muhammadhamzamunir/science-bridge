import { Schema, model, Document, Types } from "mongoose";

export type ModuleType = "funding" | "ips" | "post" | "opportunity";

export interface ISavedItem extends Document {
  userId: Types.ObjectId;   // ✅ Fix: use ObjectId instead of string
  itemId: Types.ObjectId;   // ✅ Fix: use ObjectId
  module: ModuleType;
  createdAt: Date;
}

const savedItemSchema = new Schema<ISavedItem>({
  userId: { type: Schema.Types.ObjectId, ref: "User", required: true },
  itemId: { type: Schema.Types.ObjectId, required: true },
  module: { type: String, enum: ["funding", "ips", "post", "opportunity"], required: true },
  createdAt: { type: Date, default: Date.now }
});

// Ensure unique save per user-item-module
savedItemSchema.index({ userId: 1, itemId: 1, module: 1 }, { unique: true });

export const SavedItem = model<ISavedItem>("SavedItem", savedItemSchema);
