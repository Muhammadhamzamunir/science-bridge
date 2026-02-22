// models/Notification.ts
import { Schema, model, Document, Types } from "mongoose";

export interface INotification extends Document {
  userId?: string[];             // specific recipient (null for global/system)
  sender: Types.ObjectId | string;           // user who triggered (optional for system)
  message: string;
  metadata?: Record<string, any>;
  read: boolean;
  isSystem: boolean;           // ✅ differentiate admin/system notifications
  createdAt: Date;
}

const notificationSchema = new Schema<INotification>(
  {
    userId: { type: [String] },  // optional (system notifications may not target one user)
    sender: { type: Schema.Types.ObjectId, required: true, ref: 'User' },
    message: { type: String, required: true },
    metadata: { type: Schema.Types.Mixed },
    read: { type: Boolean, default: false },
    isSystem: { type: Boolean, default: false }, // ✅ new field
  },
  { timestamps: { createdAt: true, updatedAt: false } }
);

export const Notification = model<INotification>("Notification", notificationSchema);
