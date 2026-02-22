import { Schema, Types } from "mongoose";

export interface IClaimedIPTechnology extends Document {
  userId: Types.ObjectId;
  IP_id: Types.ObjectId;
  isVerified: boolean;
  createdAt?: Date;
  updatedAt?: Date;
}

export const claimedIPTechnologiesSchema = new Schema<IClaimedIPTechnology>({
  userId: { 
    type: Schema.Types.ObjectId, 
    ref: "User", 
    required: true, 
    index: true 
  },
  IP_id: { 
    type: Schema.Types.ObjectId, 
    ref: "IP_Technology_v2", 
    required: true, 
    index: true 
  },
  isVerified: { 
    type: Boolean, 
    default: false, 
    index: true 
  }
}, { 
  timestamps: true,
  collection: "claimed_ip_technologies"
});

// Compound index to prevent duplicate claims
claimedIPTechnologiesSchema.index({ userId: 1, IP_id: 1 }, { unique: true });
