import mongoose, { Schema, Document, Types } from 'mongoose';

export interface IOpportunityApplication extends Document {
  opportunity: Types.ObjectId;
  user: Types.ObjectId;
  description?: string;
  file?: string; // path to uploaded file
  filename?: string;
  status: string; // pending, accepted, rejected
  createdAt: Date;
  updatedAt: Date;
}

const OpportunityApplicationSchema: Schema = new Schema(
  {
    opportunity: { type: Schema.Types.ObjectId, ref: 'Opportunity', required: true },
    user: { type: Schema.Types.ObjectId, ref: 'User', required: true },
    description: { type: String },
    file: { type: String }, // will store file path
    fileKey: { type: String },
    filename: { type: String },
    status: { type: String, default: 'pending' },
  },
  { timestamps: true }
);

export default mongoose.model<IOpportunityApplication>(
  'OpportunityApplication',
  OpportunityApplicationSchema
);
