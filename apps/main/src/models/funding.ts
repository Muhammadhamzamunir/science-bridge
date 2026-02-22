import mongoose, { Schema, Document, Types } from 'mongoose';

interface CustomField {
  key: string;
  value: string;
}

export interface IFunding extends Document {
  title: string;
  applicationMethod: string;
  description: string;
  stage?: string;
  focusArea?: string;
  location?: string;
  type?: string;
  fundingAmount?: string;
  deadline?: Date;
  customFields?: CustomField[];
  user: Types.ObjectId | string;
  isDeleted?: boolean;
}

const CustomFieldSchema: Schema = new Schema({
  key: { type: String, required: true },
  value: { type: String, required: true },
});

const FundingSchema: Schema = new Schema(
  {
    title: { type: String, required: true },
    applicationMethod: { type: String, required: true },
    description: { type: String, required: true },
    stage: { type: String },
    focusArea: { type: String },
    location: { type: String },
    type:{type:String},
    fundingAmount: { type: String },
    deadline: { type: Date },
    externalLink: { type: String },
    customFields: [CustomFieldSchema],
    user: { type: Schema.Types.ObjectId, required: true, ref: 'User' },
    isDeleted: { type: Boolean, default: false },
  },
  { timestamps: true }
);

export default mongoose.model<IFunding>('Funding', FundingSchema);
