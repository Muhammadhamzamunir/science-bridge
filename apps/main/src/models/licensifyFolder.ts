import mongoose, { Schema, Document } from 'mongoose';

export interface ILicensifyFolder extends Document {
  name: string;
  createdBy: mongoose.Types.ObjectId;
  sharedWith: mongoose.Types.ObjectId[];
  parentFolder?: mongoose.Types.ObjectId; // For nested folders
  isShared: boolean;
}

const LicensifyFolderSchema: Schema = new Schema(
  {
    name: { type: String, required: true },
    createdBy: { type: Schema.Types.ObjectId, ref: 'User', required: true },
    sharedWith: [{ type: Schema.Types.ObjectId, ref: 'User' }],
    parentFolder: { type: Schema.Types.ObjectId, ref: 'LicensifyFolder' },
    isShared: { type: Boolean, default: false }
  },
  { timestamps: true }
);

// Indexes
LicensifyFolderSchema.index({ createdBy: 1 });
LicensifyFolderSchema.index({ sharedWith: 1 });
LicensifyFolderSchema.index({ parentFolder: 1 });

export default mongoose.model<ILicensifyFolder>('LicensifyFolder', LicensifyFolderSchema);