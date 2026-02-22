import { Schema, Types } from "mongoose";
import { MediaSchema } from "./userFeedSchema";

export const userCommentSchema = new Schema(
  {
    postId:          { type: Schema.Types.ObjectId, ref: "UserFeed", required: true },
    author:          { type: Schema.Types.ObjectId, ref: "User", required: true },
    content:         { type: String, required: true, trim: true },
    media:           { type: [MediaSchema], default: [] },
    likes:           [{ type: Schema.Types.ObjectId, ref: "User" }],
    parentCommentId: { type: Schema.Types.ObjectId, ref: "UserComment" },
    isDeleted:       { type: Boolean, default: false },
  },
  { timestamps: true }
);
