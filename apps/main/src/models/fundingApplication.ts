import mongoose, { Schema, Document, Types } from 'mongoose';

export interface IFundingApplication extends Document {
  funding: Types.ObjectId;
  user: Types.ObjectId;
  description?: string;
  file?: string; // path to uploaded file
  fileKey?: string; // path to uploaded file
  filename?: string;
  applyVia: string;
  status: string; // pending, accepted, rejected
  createdAt: Date;
  updatedAt: Date;
}

const FundingApplicationSchema: Schema = new Schema(
  {
    funding: { type: Schema.Types.ObjectId, ref: 'Funding', required: true },
    user: { type: Schema.Types.ObjectId, ref: 'User', required: true },
    description: { type: String },
    file: { type: String }, // will store file path
    fileKey: { type: String }, // will store file path
    filename: { type: String },
    applyVia:{ type: String,required: true  }, // internal or external
    status: { type: String, default: 'pending' },
  },
  { timestamps: true }
);

export default mongoose.model<IFundingApplication>(
  'FundingApplication',
  FundingApplicationSchema
);
