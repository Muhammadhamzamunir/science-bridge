import mongoose, { Document, Schema } from 'mongoose';

export interface IAskBridgeConversation extends Document {
  user_id: mongoose.Types.ObjectId;
  conversation_id: string; // The UUID or ID from the AskBridge service
  name: string;
  created_at: Date;
  updated_at: Date;
}

const AskBridgeConversationSchema = new Schema<IAskBridgeConversation>({
  user_id: {
    type: Schema.Types.ObjectId,
    ref: 'User',
    required: true
  },
  conversation_id: {
    type: String,
    required: true,
    unique: true
  },
  name: {
    type: String,
    required: true
  }
}, {
  timestamps: {
    createdAt: 'created_at',
    updatedAt: 'updated_at'
  },
  collection: 'askbridge_conversations'
});

// Indexes
AskBridgeConversationSchema.index({ user_id: 1 });
AskBridgeConversationSchema.index({ conversation_id: 1 }, { unique: true });

export const AskBridgeConversation = mongoose.model<IAskBridgeConversation>('AskBridgeConversation', AskBridgeConversationSchema);
