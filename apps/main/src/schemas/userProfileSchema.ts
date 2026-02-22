import { Schema, Types } from "mongoose";
import { v4 as uuidv4 } from 'uuid';
const publicationSchema = new Schema({
    id: { type: String, default: uuidv4 },
    title: { type: String, trim: true },
    focusArea: { type: String, trim: true, },
    description: { type: String, trim: true},
    link: { type: String, trim: true},
    logo: { type: String, trim: true },
    date: { type: Date, required: true },
    isDeleted: { type: Boolean, default: false }
  }, { _id: false });
  
  const educationSchema = new Schema({
    id: { type: String, default: uuidv4},
    logo: { type: String, trim: true },
    institution: { type: String, trim: true },
    degree: { type: String, trim: true},
    location: { type: String, trim: true },
    startDate: { type: Date },
    endDate: { type: Date },
    description: { type: String, trim: true }
  }, { _id: false });
  
  const experienceSchema = new Schema({
    id: { type: String, default: uuidv4 },
    logo: { type: String, trim: true },
    title: { type: String, trim: true },
    company: { type: String, trim: true},
    location: { type: String, trim: true },
    startDate: { type: Date },
    endDate: { type: Date },
    description: { type: String, trim: true }
  }, { _id: false });

  const locationSchema = new Schema({
    city: { type: String, trim: true },
    state: { type: String, trim: true },
    country: { type: String, trim: true }
  }, { _id: false });
  
  
export const userProfileSchema = new Schema({
    user: { type: Types.ObjectId, ref: "User", required: true, index: true },
    headline: { type: String, trim: true },
    location: {type: locationSchema, default: null },
    about: { type: String, trim: true },
    profilePicture: { type: String, trim  : true },
    coverPicture: { type: String, trim: true },
    publications: { type: [publicationSchema], default: [] },
    education: { type: [educationSchema], default: [] },
    experience: { type: [experienceSchema], default: [] },
    ipTechnologies: { type: [Types.ObjectId], ref: "IP_Technology_v2", default: [] },
    createdAt: { type: Date, default: Date.now, index: true },
    updatedAt: { type: Date, default: Date.now }
  }, { timestamps: true });
