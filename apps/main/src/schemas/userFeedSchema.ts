import { Schema, Types } from "mongoose";

export const MediaSchema = new Schema({
    url:    { type: String, required: true },
    type:   { type: String, enum: ['image','video','document'], required: true },
    alt:    { type: String },
    order:  { type: Number, required: true, default: 0 }
});

export const userFeedSchema = new Schema({
    author:     { type: Types.ObjectId, ref: 'User', required: true, index: true },
    title:      { type: String, required: true, trim: true },
    content:    { type: String, required: true, trim: true },
    patentNumber:    { type: String, required: false, trim: true },
    grantNumber:    { type: String, required: false, trim: true },
    postType:   { 
      type: String, 
      required: false,
      // enum: ['general', 'seeking_investment', 'seeking_funding', 'research_paper','milestone','achievement'],
      index: true
    },
    media:      { type: [MediaSchema], default: [] },
    tags:       [{ 
        type: String, 
        trim: true,
        validate: {
          validator: function(v: string) {
            return v.startsWith('#');
          },
          message: 'Tags must start with #'
        }
    }],
    likes:      [{ type: Types.ObjectId, ref: 'User' }],
    comments:   [{ type: Types.ObjectId, ref: 'UserComment' }],
    isDeleted:  { type: Boolean, default: false, index: true },
    createdAt:  { type: Date, default: Date.now, index: true },
    updatedAt:  { type: Date, default: Date.now }
}, {
    timestamps: true
});
  