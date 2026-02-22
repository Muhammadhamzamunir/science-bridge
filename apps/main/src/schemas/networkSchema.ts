import { Schema, model, Document, Types } from "mongoose";


const followersSchema = new Schema({
    userId: { type: Types.ObjectId, ref: 'User', required: true, index: true },
    createdAt: { type: Date, default: Date.now },
}, { _id: false });

export const networkSchema = new Schema(
    {
        author: { type: Types.ObjectId, ref: 'User', required: true, index: true },
        followers: { type: [followersSchema], default: [] },
        following: { type: [followersSchema], default: [] }
    },
    { timestamps: true }
);