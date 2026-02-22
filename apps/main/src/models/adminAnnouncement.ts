import { Schema, model, Document } from "mongoose";
import { UserRole } from "../utils/enums";


export interface IAdminAnnouncement extends Document {
    type: "platform" | "email";
    recipients: UserRole[];
    subject: string;
    messageBody: string;
    attachments: string[];
}

const adminAnnouncementSchema = new Schema<IAdminAnnouncement>(
    {
        type: { type: String, enum: ["platform", "email"], required: true },
        recipients: { 
            type: [String], 
            enum: Object.values(UserRole), 
            required: true,
            validate: {
                validator: (arr: string[]) => arr.length > 0,
                message: "Recipients array must contain at least one recipient"
            }
        },
        subject: { type: String, required: true, trim: true },
        messageBody: { type: String, required: true },
        attachments: { type: [String], default: [] },
    },
    { timestamps: true }
);

export const AdminAnnouncement = model<IAdminAnnouncement>("AdminAnnouncement", adminAnnouncementSchema);