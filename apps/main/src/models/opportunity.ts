import mongoose, { Schema, Document, Types } from 'mongoose';

interface CustomField {
  key: string;
  value: string;
}

export interface IOpportunity extends Document {
  title: string;
  opportunityType: string;
  description: string;
  stage?: string;
  status?: string;
  focusArea?: string;
  location?: string;
  collaborationType?: string;
  role?: string;
  investmentAmount?: string;
  salary?: string;
  contactInfo?: string;
  deadline?: Date;
  customFields?: CustomField[];
  user: Types.ObjectId | string;
  isDeleted?: boolean;
}

const CustomFieldSchema: Schema = new Schema({
  key: { type: String, required: true },
  value: { type: String, required: true },
});

const OpportunitySchema: Schema = new Schema(
  {
    title: { type: String, required: true },
    opportunityType: { type: String, required: true },
    description: { type: String,required: true },
    stage: { type: String },
    status: { type: String },
    focusArea: { type: String },
    location: { type: String },
    collaborationType: { type: String },
    salary: { type: String },
    investmentAmount: { type: String },
    role: { type: String },
    contactInfo: { type: String },
    deadline: { type: Date },
    customFields: [CustomFieldSchema],
    user: { type: Schema.Types.ObjectId, required: true, ref: 'User' },
    isDeleted: { type: Boolean, default: false },
  },
  { timestamps: true }
);

export default mongoose.model<IOpportunity>('Opportunity', OpportunitySchema);
