import { Schema, model, Document } from 'mongoose';


export interface IFilter extends Document {
  key: string;
  label: string;
  groups: any[];
  updated_at: Date;
}

const FilterSchema = new Schema<IFilter>(
  {
    key: {
      type: String,
      required: true,
      trim: true,
    },
    label: {
      type: String,
      required: true,
      trim: true,
    },
    groups: {
      type: [Object],
      default: [],
    },
    updated_at: {
      type: Date,
      default: Date.now,
    },
  },
  {
    collection: 'ip_filters',
  }
);

export const IPFilter = model<IFilter>('Filter', FilterSchema);
