import { Schema, model, Document, Model } from 'mongoose';
import { DiligenceAgentResult } from '../schemas/DiligenceAgentResult';

export interface IDiligenceBridgeReport extends Document {
  IpId: string;
  userId: string;
  created_at?: Date;
  updated_at?: Date;
  job_id: string;
  message: string;
  result: DiligenceAgentResult;
  status: string;
}

const diligenceBridgeReportSchema = new Schema<IDiligenceBridgeReport>(
  {
    IpId: { type: String, required: true, index: true },
    userId: { type: String, required: true, index: true },
    created_at: { type: Date },
    updated_at: { type: Date },
    job_id: { type: String, required: true },
    message: { type: String },
    result: { type: Schema.Types.Mixed, required: true },
    status: { type: String, default: 'completed' }
  },
  {
    collection: 'diligence_reports'
  }
);

// Compound index for userId + IpId lookups
diligenceBridgeReportSchema.index({ userId: 1, IpId: 1 }, { unique: false });

export const DiligenceBridgeReport: Model<IDiligenceBridgeReport> = model<IDiligenceBridgeReport>(
  'DiligenceBridgeReport',
  diligenceBridgeReportSchema
);
