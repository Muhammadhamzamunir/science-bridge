import mongoose, { Schema, Document } from 'mongoose';

export interface ILicensify extends Document {
  name: string;
  label: string;
  filePath: string;
  fileKey?: string;
  mimeType: string;
  size: number;
  uploadedBy: mongoose.Types.ObjectId;
  sharedWith: mongoose.Types.ObjectId[];
  folder?: mongoose.Types.ObjectId; // Made optional - Reference to folder
  version: number; // Current version number
  isLatest: boolean; // Flag to identify latest version
  originalFile?: mongoose.Types.ObjectId; // Reference to original file for versions
}

const LicensifySchema: Schema = new Schema(
  {
    name: { type: String, required: true },
    label: { type: String, required: true },
    filePath: { type: String, required: true },
    fileKey: { type: String},
    mimeType: { type: String, required: true },
    size: { type: Number, required: true },
    uploadedBy: { type: Schema.Types.ObjectId, ref: 'User', required: true },
    sharedWith: [{ type: Schema.Types.ObjectId, ref: 'User' }],
    folder: { type: Schema.Types.ObjectId, ref: 'LicensifyFolder' }, // Removed required: true
    version: { type: Number, default: 1 },
    isLatest: { type: Boolean, default: true },
    originalFile: { type: Schema.Types.ObjectId, ref: 'Licensify' } // For version history
  },
  { timestamps: true }
);

// Index for efficient queries
LicensifySchema.index({ folder: 1, isLatest: 1 });
LicensifySchema.index({ originalFile: 1, version: -1 });
LicensifySchema.index({ uploadedBy: 1, isLatest: 1 }); // Added for files without folders

export default mongoose.model<ILicensify>('Licensify', LicensifySchema);