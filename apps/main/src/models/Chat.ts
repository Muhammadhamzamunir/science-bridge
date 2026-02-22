import mongoose, { Document, Schema } from 'mongoose';

export interface IMessage extends Document {
  senderId: mongoose.Types.ObjectId;
  chatId: mongoose.Types.ObjectId;
  message: string;
  messageType: 'text' | 'file' | 'image';
  fileUrl?: string;
  fileKey?: string;
  fileName?: string;
  fileSize?: number;
  isRead: mongoose.Types.ObjectId[];
  isDelivered: mongoose.Types.ObjectId[];
  timestamp: Date;
  editedAt?: Date;
  isEdited: boolean;
  replyTo?: mongoose.Types.ObjectId;
  isSystemMessage?: boolean; // New field for system messages
  isDeleted?: boolean;
}

export interface IChat extends Document {
  participants: mongoose.Types.ObjectId[];
  groupName?: string;
  groupDescription?: string;
  groupAvatar?: string;
  groupAdmins: mongoose.Types.ObjectId[];
  lastMessage?: mongoose.Types.ObjectId;
  lastMessageTime: Date;
  unreadCount: Map<string, number>;
  isArchived: Map<string, boolean>;
  isStarred: Map<string, boolean>;
  messages: mongoose.Types.ObjectId[];
  chatType: 'direct' | 'group';
  createdBy: mongoose.Types.ObjectId;
  createdAt: Date;
  updatedAt: Date;
  
  // New fields for temporary chats
  isTemporary?: boolean;
  tempUserEmail?: string;
  tempUserName?: string;
  isDeleted?: boolean;
}

const MessageSchema = new Schema<IMessage>({
  senderId: {
    type: Schema.Types.ObjectId,
    ref: 'User',
    required: true
  },
  chatId: {
    type: Schema.Types.ObjectId,
    ref: 'Chat',
    required: true
  },
  message: {
    type: String,
    required: true
  },
  messageType: {
    type: String,
    enum: ['text', 'file', 'image'],
    default: 'text'
  },
  fileUrl: String,
  fileKey: String,
  fileName: String,
  fileSize: Number,
  isRead: [{
    type: Schema.Types.ObjectId,
    ref: 'User'
  }],
  isDelivered: [{
    type: Schema.Types.ObjectId,
    ref: 'User'
  }],
  timestamp: {
    type: Date,
    default: Date.now
  },
  editedAt: Date,
  isEdited: {
    type: Boolean,
    default: false
  },
  replyTo: {
    type: Schema.Types.ObjectId,
    ref: 'Message'
  },
  isSystemMessage: {
    type: Boolean,
    default: false
  },
  isDeleted: {
    type: Boolean,
    default: false
  }
});

const ChatSchema = new Schema<IChat>({
  participants: [{
    type: Schema.Types.ObjectId,
    ref: 'User',
    required: true
  }],
  groupName: {
    type: String,
    required: function() {
      return this.chatType === 'group';
    }
  },
  groupDescription: String,
  groupAvatar: String,
  groupAdmins: [{
    type: Schema.Types.ObjectId,
    ref: 'User'
  }],
  lastMessage: {
    type: Schema.Types.ObjectId,
    ref: 'Message'
  },
  lastMessageTime: {
    type: Date,
    default: Date.now
  },
  unreadCount: {
    type: Map,
    of: Number,
    default: new Map()
  },
  isArchived: {
    type: Map,
    of: Boolean,
    default: new Map()
  },
  isStarred: {
    type: Map,
    of: Boolean,
    default: new Map()
  },
  messages: [{
    type: Schema.Types.ObjectId,
    ref: 'Message'
  }],
  chatType: {
    type: String,
    enum: ['direct', 'group'],
    default: 'direct'
  },
  createdBy: {
    type: Schema.Types.ObjectId,
    ref: 'User'
  },
  // New fields for temporary chats
  isTemporary: {
    type: Boolean,
    default: false
  },
  tempUserEmail: {
    type: String,
    lowercase: true,
    sparse: true // Only create index for non-null values
  },
  tempUserName: {
    type: String,
    sparse: true
  },
  isDeleted: {
    type: Boolean,
    default: false
  }
}, {
  timestamps: true
});

// Indexes
ChatSchema.index({ participants: 1 });
ChatSchema.index({ lastMessageTime: -1 });
ChatSchema.index({ tempUserEmail: 1 }, { sparse: true }); // Index for temporary chats
ChatSchema.index({ isTemporary: 1, tempUserEmail: 1 }); // Compound index for temporary chat queries

MessageSchema.index({ senderId: 1, chatId: 1 });
MessageSchema.index({ timestamp: -1 });
MessageSchema.index({ chatId: 1, timestamp: -1 }); // For efficient chat message retrieval

export const Message = mongoose.model<IMessage>('Message', MessageSchema);
export const Chat = mongoose.model<IChat>('Chat', ChatSchema);