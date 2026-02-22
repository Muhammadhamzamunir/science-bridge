import mongoose, { Schema, Document } from 'mongoose';

export interface IGlobalFile extends Document {
  name: string;
  label: string;
  filePath: string;
  fileKey?: string;
  mimeType: string;
  size: number;
  uploadedBy: mongoose.Types.ObjectId;
  sharedWith: mongoose.Types.ObjectId[];
  type:string
}

const GlobalFileSchema: Schema = new Schema(
  {
    name: { type: String, required: true },
    label: { type: String, required: true },
    filePath: { type: String, required: true },
    fileKey: { type: String},
    mimeType: { type: String, required: true },
    size: { type: Number, required: true },
    uploadedBy: { type: Schema.Types.ObjectId, ref: 'User', required: true },
    sharedWith: [{ type: Schema.Types.ObjectId, ref: 'User' }],
    type:{ type: String, required: true },
  },
  { timestamps: true }
);


export default mongoose.model<IGlobalFile>('GlobalFile', GlobalFileSchema);