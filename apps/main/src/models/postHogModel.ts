import { Schema, model, Document, Types } from 'mongoose';

export interface IProfileViewLog extends Document {
  viewedUserId: Types.ObjectId;
  viewerUserId?: Types.ObjectId | null;
  lastSeen: Date;
  count: number;
  createdAt: Date;
  updatedAt: Date;
}

const profileViewLogSchema = new Schema<IProfileViewLog>(
  {
    viewedUserId: { type: Schema.Types.ObjectId, ref: 'User', required: true, index: true },
    viewerUserId: { type: Schema.Types.ObjectId, ref: 'User', default: null, index: true },
    lastSeen: { type: Date, default: Date.now },
    count: { type: Number, default: 1 },
  },
  { timestamps: true }
);
profileViewLogSchema.index({ viewedUserId: 1, viewerUserId: 1 }, { unique: true });

export const ProfileViewLog = model<IProfileViewLog>('ProfileViewLog', profileViewLogSchema);
