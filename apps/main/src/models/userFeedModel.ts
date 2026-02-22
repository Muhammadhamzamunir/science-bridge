import { model, Document } from "mongoose";
import { userFeedSchema } from "../schemas/userFeedSchema";

export interface IMedia {
  url: string;
  urlKey: string;
  type: 'image' | 'video' | 'document';
  alt?: string;
  order: number;
}

export interface IUserFeed extends Document {
  author: string;
  title: string;
  content: string;
  patentNumber:string;
  grantNumber:string;
  postType: string; //'general' | 'seeking_investment' | 'seeking_funding' | 'research_paper'|'milestone'|'achievement';
  media: IMedia[];
  tags: string[];
  likes: string[];
  comments: string[];
  isDeleted?: boolean;
  createdAt: Date;
  updatedAt: Date;
}
export const UserFeed = model<IUserFeed>('UserFeed', userFeedSchema);

