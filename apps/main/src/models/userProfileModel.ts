import { model, Document, Types } from "mongoose";
import { userProfileSchema } from "../schemas/userProfileSchema";

 interface IPublication {
    image?: string;
    imageKey?: string;
    name: string;
    date: Date;
    isDeleted?: boolean;
  }
  
  interface IEducation {
    logo?: string;
    logoKey?: string;
    institution: string;
    startYear?: number;
    endYear?: number;
    description?: string;
  }
  
  interface IExperience {
    logo?: string;
    logoKey?: string;
    company: string;
    startYear: number;
    endYear?: number;
    description?: string;
  }

  interface ILocation {
    country: string;
    city?: string;
    state?: string;
  }

export interface IUserProfile extends Document {
    user: Types.ObjectId;
    headline: string;
    about: string;
    location?: ILocation;
    profilePicture: string;
    profilePictureKey: string;
    coverPicture: string;
    coverPictureKey: string;
    followers: Types.ObjectId[];
    following: Types.ObjectId[];
    publications: IPublication[];
    education: IEducation[];
    experience: IExperience[];
    posts: Types.ObjectId[];
    comments: Types.ObjectId[];
    ipTechnologies: Types.ObjectId[];
    createdAt: Date;
    updatedAt: Date;
}
export const UserProfile = model<IUserProfile>("UserProfile", userProfileSchema);