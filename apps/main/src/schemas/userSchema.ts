import { timestampedSchemaOptions } from "../types/mongoose";
import { UserRole } from "../utils/enums";
import { Schema } from "mongoose";

const providerSchema = new Schema(
  {
    provider: { type: String, required: true }, // e.g., 'google', 'github', 'facebook'
    providerAccountId: { type: String, required: true },
  },
  { _id: false }
);

export const userSchema = new Schema({
    name: {
      type: String,
      required: [true, 'Name is required'],
      trim: true
    },
    email: {
      type: String,
      required: [true, 'Email is required'],
      unique: true,
      trim: true,
      lowercase: true,
      match: [/^\w+([.-]?\w+)*@\w+([.-]?\w+)*(\.\w{2,3})+$/, 'Please enter a valid email']
    },
    password: {
      type: String,
      required: false, // Optional now - not required for OAuth users
      minlength: [6, 'Password must be at least 6 characters long']
    },
    providers: {
      type: [providerSchema],
      default: []
    },
    role: {
      type: String,
      enum: Object.values(UserRole),
      required: [true, 'Role is required']
    },
    location: {
      type: String,
      required: [true, 'Location is required'],
      trim: true
    },
    headline: {
      type: String,
      trim: true
    },
    avatar: {
      type: String,
    },
    isVerified: {
      type: Boolean,
      default: false
    },
    preferences: {
      type: [String],
      default: []
    },
    additionalEmails: {
      type: [String],
      default: [],
      validate: {
        validator: function(arr: string[]) {
          if (!Array.isArray(arr)) return false;
          const emailRegex = /^\w+([.-]?\w+)*@\w+([.-]?\w+)*(\.\w{2,3})+$/;
          return arr.every(e => typeof e === 'string' && emailRegex.test(e));
        },
        message: 'All additional emails must be valid email addresses'
      }
    },
    tier: {
      type: String,
      default: 'TR-01'
    },
    isDeleted: {
      type: Boolean,
      default: false
    },
    isDisabled: {
      type: Boolean,
      default: false
    },
    blocks: {
      type: [
        new Schema(
          {
            user: { type: Schema.Types.ObjectId, ref: 'User', required: true },
            scopes: { type: [String], default: [] }, // e.g., ['notifications', 'messages', 'everything']
          },
          { _id: false }
        ),
      ],
      default: [],
    }
  }, timestampedSchemaOptions);