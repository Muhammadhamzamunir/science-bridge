// models/Report.ts
import { Schema, model, Document, Types } from "mongoose";

export type ReportTargetType =
  | "user"
  | "post"
  | "opportunity"
  | "funding"
  | "chat"
  | "comment";

export interface IReport extends Document {
  reporter: Types.ObjectId;
  targetType: ReportTargetType;   
  targetId: Types.ObjectId;       
  reason: string;                 
  details?: string;             
  status: "pending" | "reviewed" | "resolved";
  isResolved?: boolean;
  createdAt: Date;
  updatedAt: Date;
}

const reportSchema = new Schema<IReport>(
  {
    reporter: { type: Schema.Types.ObjectId, ref: "User", required: true },

    targetType: {
      type: String,
      enum: ["user", "post", "opportunity", "funding", "chat", "comment"],
      required: true,
    },

    targetId: {
      type: Schema.Types.ObjectId,
      required: true,
      refPath: 'targetModel', // dynamic ref (we’ll define this virtual below)
    },

    reason: { type: String, required: true },
    details: { type: String },
    status: {
      type: String,
      enum: ["pending", "reviewed", "resolved"],
      default: "pending",
    },
    isResolved: {
      type: Boolean,
      default: false,
    },
  },
  { timestamps: true }
);

// Map targetType to actual model names
reportSchema.virtual('targetModel').get(function (this: any) {
  const mapping: Record<string, string> = {
    user: 'User',
    post: 'UserFeed',
    opportunity: 'Opportunity',
    funding: 'Funding',
    chat: 'Chat',
    comment: 'UserComment',
  };
  return mapping[this.targetType];
});

export const Report = model<IReport>("Report", reportSchema);
