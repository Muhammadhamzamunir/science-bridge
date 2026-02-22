import { Document } from 'mongoose';

export interface BaseDocument extends Document {
  createdAt: Date;
  updatedAt: Date;
}

export interface TimestampedDocument {
  createdAt: Date;
  updatedAt: Date;
}

// Add this to your MongoDB schemas using timestamps: true
export const timestampedSchemaOptions = {
  timestamps: true,
}; 