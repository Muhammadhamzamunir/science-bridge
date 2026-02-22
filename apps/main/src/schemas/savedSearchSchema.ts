import { Schema, Document, Types } from "mongoose";

export const savedSearchSchema = new Schema(
  {
    userId: { type: Types.ObjectId, ref: "User", required: true, index: true },
    label: { type: String, trim: true, required: true },

    // filters changed from string[] -> object
    filters: { type: Schema.Types.Mixed, default: {} },

    notify: {
      enabled: { type: Boolean, default: false },
      scope: {
        type: String,
        enum: ["in_app", "in_app_and_email"],
        default: "in_app",
      },
      cadence: {
        type: String,
        enum: ["daily", "weekly", "monthly"],
        default: "weekly",
      },
    },

    timeline: {
      from: { type: Date },
      to: { type: Date },
    },

    // analytics: {
    //   totalRuns: { type: Number, default: 0 },
    //   totalResults: { type: Number, default: 0 },
    //   avgResultsPerRun: { type: Number, default: 0 },
    //   openRate: { type: Number, default: 0 },
    //   clickRate: { type: Number, default: 0 },
    //   conversionRate: { type: Number, default: 0 },
    // },
  },
  { timestamps: true }
);

savedSearchSchema.index({ userId: 1, label: 1 }, { unique: true });
