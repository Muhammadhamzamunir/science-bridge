import mongoose, { Schema, Document } from 'mongoose';

export interface IEquitableFolder extends Document {
  name: string;
  createdBy: mongoose.Types.ObjectId;
  sharedWith: mongoose.Types.ObjectId[];
  parentFolder?: mongoose.Types.ObjectId; // For nested folders
  isShared: boolean;
}

const EquitableFolderSchema: Schema = new Schema(
  {
    name: { type: String, required: true },
    createdBy: { type: Schema.Types.ObjectId, ref: 'User', required: true },
    sharedWith: [{ type: Schema.Types.ObjectId, ref: 'User' }],
    parentFolder: { type: Schema.Types.ObjectId, ref: 'EquitableFolder' },
    isShared: { type: Boolean, default: false }
  },
  { timestamps: true }
);

// Indexes
EquitableFolderSchema.index({ createdBy: 1 });
EquitableFolderSchema.index({ sharedWith: 1 });
EquitableFolderSchema.index({ parentFolder: 1 });

export default mongoose.model<IEquitableFolder>('EquitableFolder', EquitableFolderSchema);