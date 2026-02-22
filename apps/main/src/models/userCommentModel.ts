import { model, Document, Types } from "mongoose";
import { userCommentSchema } from "../schemas/userCommentSchema";
import { IMedia } from "./userFeedModel";

export interface IUserComment extends Document {
  postId: Types.ObjectId;
  author: Types.ObjectId;
  content: string;
  media?: IMedia[];
  likes: Types.ObjectId[];
  parentCommentId?: Types.ObjectId;
  isDeleted?: boolean;
  createdAt: Date;
  updatedAt: Date;
}

export const UserComment = model<IUserComment>("UserComment", userCommentSchema);
