import { Request, Response } from 'express';
import { Chat, Message } from '../models/Chat';
import mongoose from 'mongoose';
import { getSocketInstance } from '../socket/socket';
import { User } from '../models/userModel';
import { createNotification } from '../utils/notification';
import { sendEmail } from '../utils/email';
import { renderTemplate } from '../utils/template';
import { IPTechnology } from '../schemas/ipTechnologies';
import { S3Service } from '../utils/s3';



export const createOrGetChat = async (req: any, res: Response) => {
  try {
    const { participantId } = req.body;
    const userId = req.user.userId;

    if (!participantId || !mongoose.Types.ObjectId.isValid(participantId)) {
      return res.status(400).json({
        success: false,
        error: 'Valid participant ID is required'
      });
    }

    // Check if participant exists
    const participant = await User.findById(participantId);
    if (!participant) {
      return res.status(404).json({
        success: false,
        error: 'Participant not found'
      });
    }

    // Check if chat already exists (excluding deleted chats)
    let chat = await Chat.findOne({
      chatType: 'direct',
      participants: { $all: [userId, participantId], $size: 2 },
      isDeleted: { $ne: true }
    }).populate('participants', 'name email avatar role')
     .populate('lastMessage');

    if (!chat) {
      // Create new chat
      chat = new Chat({
        participants: [userId, participantId],
        chatType: 'direct',
        unreadCount: new Map([[userId, 0], [participantId, 0]]),
        isArchived: new Map([[userId, false], [participantId, false]]),
        isStarred: new Map([[userId, false], [participantId, false]]),
        createdBy: userId
      });
      await chat.save();
      await chat.populate('participants', 'name email avatar role');
    }

    res.json({
      success: true,
      data: chat
    });
  } catch (error) {
    console.error('Create/Get Chat Error:', error);
    res.status(500).json({
      success: false,
      error: 'Failed to create or get chat'
    });
  }
};

export const createGroupChat = async (req: any, res: Response) => {
  try {
    const { participants, groupName, groupDescription } = req.body;
    const userId = req.user.userId;

    if (!participants || !Array.isArray(participants) || participants.length < 2) {
      return res.status(400).json({
        success: false,
        error: 'At least 2 participants are required for a group chat'
      });
    }

    if (!groupName) {
      return res.status(400).json({
        success: false,
        error: 'Group name is required'
      });
    }

    // Validate all participant IDs
    for (const participantId of participants) {
      if (!mongoose.Types.ObjectId.isValid(participantId)) {
        return res.status(400).json({
          success: false,
          error: 'Invalid participant ID'
        });
      }
    }

    // Include creator in participants if not already included
    const allParticipants = [...new Set([userId, ...participants])];

    // Verify all participants exist
    const users = await User.find({ _id: { $in: allParticipants } });
    if (users.length !== allParticipants.length) {
      return res.status(404).json({
        success: false,
        error: 'Some participants not found'
      });
    }

    // Create unread count map for all participants
    const unreadCountMap = new Map();
    const isArchivedMap = new Map();
    const isStarredMap = new Map();

    allParticipants.forEach(participantId => {
      unreadCountMap.set(participantId.toString(), 0);
      isArchivedMap.set(participantId.toString(), false);
      isStarredMap.set(participantId.toString(), false);
    });

    const groupChat = new Chat({
      participants: allParticipants,
      groupName,
      groupDescription,
      chatType: 'group',
      groupAdmins: [userId],
      createdBy: userId,
      unreadCount: unreadCountMap,
      isArchived: isArchivedMap,
      isStarred: isStarredMap
    });

    await groupChat.save();
    await groupChat.populate('participants', 'name email avatar role');

    // Notify all participants about the new group
    const io = getSocketInstance();
    allParticipants.forEach(participantId => {
      if (participantId.toString() !== userId) {
        io.to(participantId.toString()).emit('newGroupChat', {
          chat: groupChat
        });
      }
    });

    res.json({
      success: true,
      data: groupChat
    });
  } catch (error) {
    console.error('Create Group Chat Error:', error);
    res.status(500).json({
      success: false,
      error: 'Failed to create group chat'
    });
  }
};

export const addMembersToGroup = async (req: any, res: Response) => {
  try {
    const { chatId } = req.params;
    const { participants } = req.body;
    const userId = req.user.userId;

    if (!mongoose.Types.ObjectId.isValid(chatId)) {
      return res.status(400).json({
        success: false,
        error: 'Invalid chat ID'
      });
    }

    if (!participants || !Array.isArray(participants) || participants.length === 0) {
      return res.status(400).json({
        success: false,
        error: 'At least one participant is required'
      });
    }

    const chat = await Chat.findOne({
      _id: chatId,
      chatType: 'group',
      participants: userId,
      isDeleted: { $ne: true }
    }).populate('participants', 'name email avatar role');

    if (!chat) {
      return res.status(404).json({
        success: false,
        error: 'Group chat not found'
      });
    }

    // Check if user is admin
    if (!chat.groupAdmins.includes(userId)) {
      return res.status(403).json({
        success: false,
        error: 'Only group admins can add members'
      });
    }

    // Validate participant IDs and check if they already exist
    const newParticipants = [];
    for (const participantId of participants) {
      if (!mongoose.Types.ObjectId.isValid(participantId)) {
        continue;
      }
      if (!chat.participants.some(p => p._id.toString() === participantId)) {
        newParticipants.push(participantId);
      }
    }

    if (newParticipants.length === 0) {
      return res.status(400).json({
        success: false,
        error: 'No new participants to add'
      });
    }

    // Verify new participants exist
    const users = await User.find({ _id: { $in: newParticipants } });
    if (users.length !== newParticipants.length) {
      return res.status(404).json({
        success: false,
        error: 'Some participants not found'
      });
    }

    // Add new participants
    chat.participants.push(...newParticipants);

    // Update maps for new participants
    newParticipants.forEach(participantId => {
      chat.unreadCount.set(participantId.toString(), 0);
      chat.isArchived.set(participantId.toString(), false);
      chat.isStarred.set(participantId.toString(), false);
    });

    await chat.save();
    await chat.populate('participants', 'name email avatar role');

    // Notify all participants about new members
    const io = getSocketInstance();
    chat.participants.forEach(participantId => {
      io.to(participantId._id.toString()).emit('membersAdded', {
        chatId,
        newMembers: users,
        addedBy: userId
      });
    });

    res.json({
      success: true,
      data: chat
    });
  } catch (error) {
    console.error('Add Members Error:', error);
    res.status(500).json({
      success: false,
      error: 'Failed to add members'
    });
  }
};

export const getUserChats = async (req: any, res: Response) => {
  try {
    const userId = req.user.userId;
    const { type = 'general' } = req.query;
    
    let filter: any = { 
      participants: userId,
      isDeleted: { $ne: true }
    };

    if (type === 'archive') {
      filter[`isArchived.${userId}`] = true;
    } else if (type === 'starred') {
      filter[`isStarred.${userId}`] = true;
    } else if (type === 'requests') {
      filter[`unreadCount.${userId}`] = { $gt: 0 };
    } else {
      filter[`isArchived.${userId}`] = { $ne: true };
    }

    const chats = await Chat.find(filter)
      .populate('participants', 'name email avatar role')
      .populate('lastMessage')
      .sort({ lastMessageTime: -1 });

    const formattedChats = chats.map(chat => {
      if (chat.chatType === 'group') {
        return {
          _id: chat._id,
          chatType: 'group',
          groupName: chat.groupName,
          groupDescription: chat.groupDescription,
          groupAvatar: chat.groupAvatar,
          participants: chat.participants,
          isAdmin: chat.groupAdmins.includes(userId),
          lastMessage: chat.lastMessage,
          lastMessageTime: chat.lastMessageTime,
          unreadCount: chat.unreadCount.get(userId) || 0,
          isArchived: chat.isArchived.get(userId) || false,
          isStarred: chat.isStarred.get(userId) || false
        };
      } else {
        const otherParticipant = chat.participants.find((p: any) => p._id.toString() !== userId);
        return {
          _id: chat._id,
          chatType: 'direct',
          participant: otherParticipant,
          lastMessage: chat.lastMessage,
          lastMessageTime: chat.lastMessageTime,
          unreadCount: chat.unreadCount.get(userId) || 0,
          isArchived: chat.isArchived.get(userId) || false,
          isStarred: chat.isStarred.get(userId) || false
        };
      }
    });

    res.json({
      success: true,
      data: formattedChats
    });
  } catch (error) {
    console.error('Get User Chats Error:', error);
    res.status(500).json({
      success: false,
      error: 'Failed to get chats'
    });
  }
};

export const getChatMessages = async (req: any, res: Response) => {
  try {
    const { chatId } = req.params;
    const userId = req.user.userId;
    const { page = 1, limit = 50 } = req.query;

    if (!mongoose.Types.ObjectId.isValid(chatId)) {
      return res.status(400).json({
        success: false,
        error: 'Invalid chat ID'
      });
    }

    const chat = await Chat.findOne({
      _id: chatId,
      participants: userId,
      isDeleted: { $ne: true }
    });

    if (!chat) {
      return res.status(404).json({
        success: false,
        error: 'Chat not found or access denied'
      });
    }

    const skip = (Number(page) - 1) * Number(limit);

    const messages = await Message.find({ 
      chatId,
      isDeleted: { $ne: true }
    })
      .populate('senderId', 'name avatar')
      .populate('replyTo')
      .sort({ timestamp: -1 })
      .skip(skip)
      .limit(Number(limit));

    // Mark messages as read (excluding deleted messages)
    await Message.updateMany(
      {
        chatId,
        senderId: { $ne: userId },
        isRead: { $ne: userId },
        isDeleted: { $ne: true }
      },
      { $addToSet: { isRead: userId } }
    );

    // Reset unread count
    chat.unreadCount.set(userId, 0);
    await chat.save();

    res.json({
      success: true,
      data: {
        messages: messages.reverse(),
        hasMore: messages.length === Number(limit),
        currentPage: Number(page)
      }
    });
  } catch (error) {
    console.error('Get Chat Messages Error:', error);
    res.status(500).json({
      success: false,
      error: 'Failed to get messages'
    });
  }
};

export const sendMessage = async (req: any, res: Response) => {
  try {
    const { chatId } = req.params;
    const { message, messageType = 'text', replyTo } = req.body;
    const userId = req.user.userId;
    const file = req.file;

    if (!mongoose.Types.ObjectId.isValid(chatId)) {
      return res.status(400).json({
        success: false,
        error: 'Invalid chat ID'
      });
    }

    const chat = await Chat.findOne({
      _id: chatId,
      participants: userId,
      isDeleted: { $ne: true }
    }).populate('participants', 'name email avatar role');

    if (!chat) {
      return res.status(404).json({
        success: false,
        error: 'Chat not found or access denied'
      });
    }

    // Create message object
    const messageData: any = {
      senderId: userId,
      chatId,
      message: message || '',
      messageType,
      replyTo: replyTo || undefined,
      isRead: [userId],
      isDelivered: chat.participants.map(p => p._id)
    };

    if (file && (messageType === 'file' || messageType === 'image')) {
      const result = await S3Service.uploadFile(file, 'public', 'chat-files');
      messageData.fileUrl = result.url;
      messageData.fileKey = result.key;
      messageData.fileName = file.originalname;
      messageData.fileSize = file.size;
    }

    const newMessage = new Message(messageData);
    await newMessage.save();
    
    await newMessage.populate([
      { path: 'senderId', select: 'name profilePicture' },
      { path: 'replyTo' }
    ]);

    // Update chat
    chat.lastMessage = newMessage._id as any;
    chat.lastMessageTime = new Date();
    chat.messages.push(newMessage._id as any);
    
    // Increment unread count for all participants except sender
    chat.participants.forEach(participant => {
      const participantId = participant._id.toString();
      if (participantId !== userId) {
        const currentUnreadCount = chat.unreadCount.get(participantId) || 0;
        chat.unreadCount.set(participantId, currentUnreadCount + 1);
      }
    });
    
    await chat.save();

    // Create notifications for participants
    const otherParticipants = chat.participants.filter(p => p._id.toString() !== userId);
    
    for (const participant of otherParticipants) {
      const participantUnreadCount = chat.unreadCount.get(participant._id.toString()) || 0;
      if (participantUnreadCount === 1) {
        await createNotification(
          chat.chatType === 'group' 
            ? `New message in ${chat.groupName}`
            : `Sent you a message`,
          {
            userId: participant._id,
            sender: userId,
            metadata: {
              chatId: chat._id,
              messageId: newMessage._id,
              messageType: newMessage.messageType,
              chatType: chat.chatType
            },
            isSystem: false
          }
        );
      }
    }

    // Emit socket event
    const io = getSocketInstance();
    otherParticipants.forEach(participant => {
      io.to(participant._id.toString()).emit('newMessage', {
        chatId,
        message: newMessage,
        chat: {
          _id: chat._id,
          chatType: chat.chatType,
          groupName: chat.groupName,
          participant: chat.chatType === 'direct' 
            ? chat.participants.find((p: any) => p._id.toString() === userId)
            : null,
          participants: chat.participants,
          lastMessage: newMessage,
          lastMessageTime: chat.lastMessageTime,
          unreadCount: chat.unreadCount.get(participant._id.toString()) || 0
        }
      });
    });

    res.json({
      success: true,
      data: newMessage
    });
  } catch (error) {
    console.error('Send Message Error:', error);
    res.status(500).json({
      success: false,
      error: 'Failed to send message'
    });
  }
};

export const editMessage = async (req: any, res: Response) => {
  try {
    const { messageId } = req.params;
    const { message } = req.body;
    const userId = req.user.userId;

    if (!mongoose.Types.ObjectId.isValid(messageId)) {
      return res.status(400).json({
        success: false,
        error: 'Invalid message ID'
      });
    }

    const existingMessage = await Message.findOne({
      _id: messageId,
      senderId: userId,
      isDeleted: { $ne: true }
    });

    if (!existingMessage) {
      return res.status(404).json({
        success: false,
        error: 'Message not found or unauthorized'
      });
    }

    existingMessage.message = message;
    existingMessage.isEdited = true;
    existingMessage.editedAt = new Date();
    await existingMessage.save();

    await existingMessage.populate([
      { path: 'senderId', select: 'name profilePicture' },
      { path: 'replyTo' }
    ]);

    // Get chat participants to emit to
    const chat = await Chat.findById(existingMessage.chatId);
    if (chat) {
      const io = getSocketInstance();
      chat.participants.forEach(participantId => {
        if (participantId.toString() !== userId) {
          io.to(participantId.toString()).emit('messageEdited', {
            messageId,
            message: existingMessage
          });
        }
      });
    }

    res.json({
      success: true,
      data: existingMessage
    });
  } catch (error) {
    console.error('Edit Message Error:', error);
    res.status(500).json({
      success: false,
      error: 'Failed to edit message'
    });
  }
};

export const deleteMessage = async (req: any, res: Response) => {
  try {
    const { messageId } = req.params;
    const userId = req.user.userId;

    if (!mongoose.Types.ObjectId.isValid(messageId)) {
      return res.status(400).json({
        success: false,
        error: 'Invalid message ID'
      });
    }

    const message = await Message.findOne({
      _id: messageId,
      senderId: userId,
      isDeleted: { $ne: true }
    });

    if (!message) {
      return res.status(404).json({
        success: false,
        error: 'Message not found or unauthorized'
      });
    }

    // Soft delete message instead of hard delete
    await Message.findByIdAndUpdate(messageId, { isDeleted: true });

    // Update chat if this was the last message
    const chat = await Chat.findById(message.chatId);
    if (chat && chat.lastMessage?.toString() === messageId) {
      const lastMessage = await Message.findOne({
        chatId: chat._id,
        isDeleted: { $ne: true }
      }).sort({ timestamp: -1 });

      chat.lastMessage = lastMessage?._id as any;
      chat.lastMessageTime = lastMessage?.timestamp || chat.lastMessageTime;
      chat.messages = chat.messages.filter(id => id.toString() !== messageId);
      await chat.save();
    }

    // Emit socket event
    if (chat) {
      const io = getSocketInstance();
      chat.participants.forEach(participantId => {
        if (participantId.toString() !== userId) {
          io.to(participantId.toString()).emit('messageDeleted', {
            messageId,
            chatId: chat._id
          });
        }
      });
    }

    res.json({
      success: true,
      message: 'Message deleted successfully'
    });
  } catch (error) {
    console.error('Delete Message Error:', error);
    res.status(500).json({
      success: false,
      error: 'Failed to delete message'
    });
  }
};

export const markMessagesAsRead = async (req: any, res: Response) => {
  try {
    const { chatId } = req.params;
    const userId = req.user.userId;

    if (!mongoose.Types.ObjectId.isValid(chatId)) {
      return res.status(400).json({
        success: false,
        error: 'Invalid chat ID'
      });
    }

    const chat = await Chat.findOne({
      _id: chatId,
      participants: userId,
      isDeleted: { $ne: true }
    });

    if (!chat) {
      return res.status(404).json({
        success: false,
        error: 'Chat not found'
      });
    }

    await Message.updateMany(
      {
        chatId,
        senderId: { $ne: userId },
        isRead: { $ne: userId },
        isDeleted: { $ne: true }
      },
      { $addToSet: { isRead: userId } }
    );

    chat.unreadCount.set(userId, 0);
    await chat.save();

    res.json({
      success: true,
      message: ''
    });
  } catch (error) {
    console.error('Mark Messages Read Error:', error);
    res.status(500).json({
      success: false,
      error: 'Failed to mark messages as read'
    });
  }
};

export const toggleChatArchive = async (req: any, res: Response) => {
  try {
    const { chatId } = req.params;
    const userId = req.user.userId;

    if (!mongoose.Types.ObjectId.isValid(chatId)) {
      return res.status(400).json({
        success: false,
        error: 'Invalid chat ID'
      });
    }

    const chat = await Chat.findOne({
      _id: chatId,
      participants: userId,
      isDeleted: { $ne: true }
    });

    if (!chat) {
      return res.status(404).json({
        success: false,
        error: 'Chat not found'
      });
    }

    const currentArchiveStatus = chat.isArchived.get(userId) || false;
    chat.isArchived.set(userId, !currentArchiveStatus);
    await chat.save();

    res.json({
      success: true,
      data: {
        isArchived: !currentArchiveStatus
      }
    });
  } catch (error) {
    console.error('Toggle Archive Error:', error);
    res.status(500).json({
      success: false,
      error: 'Failed to toggle archive status'
    });
  }
};

export const toggleChatStar = async (req: any, res: Response) => {
  try {
    const { chatId } = req.params;
    const userId = req.user.userId;

    if (!mongoose.Types.ObjectId.isValid(chatId)) {
      return res.status(400).json({
        success: false,
        error: 'Invalid chat ID'
      });
    }

    const chat = await Chat.findOne({
      _id: chatId,
      participants: userId,
      isDeleted: { $ne: true }
    });

    if (!chat) {
      return res.status(404).json({
        success: false,
        error: 'Chat not found'
      });
    }

    const currentStarStatus = chat.isStarred.get(userId) || false;
    chat.isStarred.set(userId, !currentStarStatus);
    await chat.save();

    res.json({
      success: true,
      data: {
        isStarred: !currentStarStatus
      }
    });
  } catch (error) {
    console.error('Toggle Star Error:', error);
    res.status(500).json({
      success: false,
      error: 'Failed to toggle star status'
    });
  }
};

export const deleteChat = async (req: any, res: Response) => {
  try {
    const { chatId } = req.params;
    const userId = req.user.userId;

    if (!mongoose.Types.ObjectId.isValid(chatId)) {
      return res.status(400).json({
        success: false,
        error: 'Invalid chat ID'
      });
    }

    const chat = await Chat.findOne({
      _id: chatId,
      participants: userId,
      isDeleted: { $ne: true }
    });

    if (!chat) {
      return res.status(404).json({
        success: false,
        error: 'Chat not found'
      });
    }

    // Soft delete all messages in the chat
    await Message.updateMany({ chatId }, { isDeleted: true });

    // Soft delete the chat
    await Chat.findByIdAndUpdate(chatId, { isDeleted: true });

    res.json({
      success: true,
      message: 'Chat deleted successfully'
    });
  } catch (error) {
    console.error('Delete Chat Error:', error);
    res.status(500).json({
      success: false,
      error: 'Failed to delete chat'
    });
  }
};

export const reportChat = async (req: any, res: Response) => {
  try {
    const { chatId } = req.params;
    const { reason, description } = req.body;
    const userId = req.user.userId;

    if (!mongoose.Types.ObjectId.isValid(chatId)) {
      return res.status(400).json({
        success: false,
        error: 'Invalid chat ID'
      });
    }

    const chat = await Chat.findOne({
      _id: chatId,
      participants: userId,
      isDeleted: { $ne: true }
    }).populate('participants', 'name email avatar role');

    if (!chat) {
      return res.status(404).json({
        success: false,
        error: 'Chat not found'
      });
    }

    // Log the report
    console.log('Chat Report:', {
      chatId,
      reportedBy: userId,
      reason,
      description,
      chatType: chat.chatType,
      participants: chat.participants
    });

    res.json({
      success: true,
      message: 'Chat reported successfully'
    });
  } catch (error) {
    console.error('Report Chat Error:', error);
    res.status(500).json({
      success: false,
      error: 'Failed to report chat'
    });
  }
};







export const createOrGetChatByEmail = async (req: any, res: Response) => {
  try {
    const { email,ipId } = req.body;
    const userId = req.user.userId;

    if (!email || !email.trim()) {
      return res.status(400).json({
        success: false,
        error: 'Email is required'
      });
    }

    if (!ipId) {
      return res.status(400).json({
        success: false,
        error: 'Ip is required'
      });
    }

    // Validate email format
    const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
    if (!emailRegex.test(email.trim())) {
      return res.status(400).json({
        success: false,
        error: 'Invalid email format'
      });
    }

    const normalizedEmail = email.trim().toLowerCase();

    // Get current user info
    const currentUser = await User.findById(userId);
    if (!currentUser) {
      return res.status(404).json({
        success: false,
        error: 'Current user not found'
      });
    }

    // Check if user is trying to chat with themselves
    if (currentUser.email.toLowerCase() === normalizedEmail) {
      return res.status(400).json({
        success: false,
        error: 'Cannot create chat with yourself'
      });
    }

    // Try to find user with the email
    let targetUser:any = await User.findOne({ 
      email: { $regex: new RegExp(`^${normalizedEmail}$`, 'i') } 
    });

    let chat;
    let isTemporaryChat = false;

    if (targetUser) {
      // User exists - create/get normal chat (excluding deleted chats)
      chat = await Chat.findOne({
        chatType: 'direct',
        participants: { $all: [userId, targetUser._id], $size: 2 },
        isDeleted: { $ne: true }
      }).populate('participants', 'name email avatar role')
       .populate('lastMessage');

      if (!chat) {
        // Create new chat with existing user
        chat = new Chat({
          participants: [userId, targetUser._id],
          chatType: 'direct',
          unreadCount: new Map([[userId, 0], [targetUser._id.toString(), 0]]),
          isArchived: new Map([[userId, false], [targetUser._id.toString(), false]]),
          isStarred: new Map([[userId, false], [targetUser._id.toString(), false]]),
          createdBy: userId
        });
        await chat.save();
        await chat.populate('participants', 'name email avatar role');
      }
    } else {
      // User doesn't exist - create temporary chat
      isTemporaryChat = true;



      //send Email
      const ip:any = await IPTechnology.findById(ipId)
      if(!ip){
        return res.status(404).json({
          success: false,
          error: 'IP Technology not found'
        });
      }
      const ipDetails = {
        title:ip.details.title ||'',
        mainSector: ip?.tagging?.mainSector[0] || ''
      }
    const signupUrl = `${process.env.APP_URL}/signup`
        const payload = {
  senderFirstName: currentUser?.name, 
  senderEmployer: currentUser?.headline,     // sender’s company
  senderName: currentUser?.name,        // sender’s full name
  // recipientName: user?.name,           // recipient (the one getting the email)
  technologyName: ipDetails?.title, // technology title
  signupUrl: signupUrl // dynamic link with optional tracking
};

const emailHtml = await renderTemplate("non-user-ip-email", payload);

await sendEmail({
  // to: normalizedEmail,
  to: 'git4001@med.cornell.edu',
  subject: `${payload.senderFirstName} from ${payload.senderEmployer} sent you a message on ScienceBridge regarding ${payload.technologyName}`,
  html: emailHtml
});
      

      
      // Check if temporary chat already exists with this email (excluding deleted chats)
      chat = await Chat.findOne({
        chatType: 'direct',
        participants: userId,
        tempUserEmail: normalizedEmail,
        isDeleted: { $ne: true }
      }).populate('participants', 'name email avatar role')
       .populate('lastMessage');

      if (!chat) {
        // Create temporary chat
        chat = new Chat({
          participants: [userId],
          chatType: 'direct',
          tempUserEmail: normalizedEmail,
          tempUserName: normalizedEmail.split('@')[0], // Use part before @ as temp name
          unreadCount: new Map([[userId, 0]]),
          isArchived: new Map([[userId, false]]),
          isStarred: new Map([[userId, false]]),
          createdBy: userId,
          isTemporary: true
        });
        await chat.save();
        await chat.populate('participants', 'name email avatar role');

        // Create an automatic message from the current user
        const welcomeMessage = new Message({
          senderId: userId,
          chatId: chat._id,
          message: `Hi ${email}, I'm interested in your ${ipDetails.title} IP in ${ipDetails.mainSector}. Join ScienceBridge to discuss details.`,
          messageType: 'text',
          isRead: [userId],
          isDelivered: [userId],
          isSystemMessage: true // Mark as system message to style differently on frontend
        });
        await welcomeMessage.save();
        await welcomeMessage.populate([
          { path: 'senderId', select: 'name avatar' }
        ]);

        // Update chat with the welcome message
        chat.lastMessage = welcomeMessage._id as any;
        chat.lastMessageTime = new Date();
        chat.messages = [welcomeMessage._id as any];
        await chat.save();
      }
      else{
        // Create an automatic message from the current user
        const welcomeMessage = new Message({
          senderId: userId,
          chatId: chat._id,
          message: `Hi ${email}, I'm interested in your ${ipDetails.title} IP in ${ipDetails.mainSector}. Join ScienceBridge to discuss details.`,
          messageType: 'text',
          isRead: [userId],
          isDelivered: [userId],
          isSystemMessage: true // Mark as system message to style differently on frontend
        });
        await welcomeMessage.save();
        await welcomeMessage.populate([
          { path: 'senderId', select: 'name avatar' }
        ]);

        // Update chat with the welcome message
        chat.lastMessage = welcomeMessage._id as any;
        chat.lastMessageTime = new Date();
        chat.messages = [welcomeMessage._id as any];
        await chat.save();
      }
    }

    // Format response
    const responseData = {
      _id: chat._id,
      chatType: chat.chatType,
      participants: chat.participants,
      lastMessage: chat.lastMessage,
      lastMessageTime: chat.lastMessageTime,
      unreadCount: chat.unreadCount.get(userId) || 0,
      isArchived: chat.isArchived.get(userId) || false,
      isStarred: chat.isStarred.get(userId) || false,
      isTemporary: isTemporaryChat,
      tempUserEmail: isTemporaryChat ? normalizedEmail : undefined,
      targetUserExists: !isTemporaryChat
    };

    res.json({
      success: true,
      data: responseData,
      message: ''
      // isTemporaryChat 
      //   ? 'Temporary chat created. The user will be notified when they join the platform.'
      //   : 'Chat created/retrieved successfully.'
    });
  } catch (error) {
    console.error('Create/Get Chat by Email Error:', error);
    res.status(500).json({
      success: false,
      error: 'Failed to create or get chat'
    });
  }
};



export const getUserChatsEnhanced = async (req: any, res: Response) => {
  try {
    const userId = req.user.userId;
    const { type = 'general' } = req.query;
    
    let filter: any = { 
      $or: [
        { participants: userId },
        { participants: userId, isTemporary: true }
      ],
      isDeleted: { $ne: true }
    };

    if (type === 'archive') {
      filter[`isArchived.${userId}`] = true;
    } else if (type === 'starred') {
      filter[`isStarred.${userId}`] = true;
    } else if (type === 'requests') {
      filter[`unreadCount.${userId}`] = { $gt: 0 };
    } else {
      filter[`isArchived.${userId}`] = { $ne: true };
    }

    const chats = await Chat.find(filter)
      .populate('participants', 'name email avatar role')
      .populate('lastMessage')
      .sort({ lastMessageTime: -1 });

    const formattedChats = chats.map(chat => {
      if (chat.chatType === 'group') {
        return {
          _id: chat._id,
          chatType: 'group',
          groupName: chat.groupName,
          groupDescription: chat.groupDescription,
          groupAvatar: chat.groupAvatar,
          participants: chat.participants,
          isAdmin: chat.groupAdmins.includes(userId),
          lastMessage: chat.lastMessage,
          lastMessageTime: chat.lastMessageTime,
          unreadCount: chat.unreadCount.get(userId) || 0,
          isArchived: chat.isArchived.get(userId) || false,
          isStarred: chat.isStarred.get(userId) || false
        };
      } else {
        // Handle temporary chats
        if (chat.isTemporary && chat.tempUserEmail) {
          return {
            _id: chat._id,
            chatType: 'direct',
            participant: {
              _id: `temp_${chat.tempUserEmail}`,
              name: chat.tempUserName || chat.tempUserEmail.split('@')[0],
              email: chat.tempUserEmail,
              avatar: null,
              role: 'pending'
            },
            lastMessage: chat.lastMessage,
            lastMessageTime: chat.lastMessageTime,
            unreadCount: chat.unreadCount.get(userId) || 0,
            isArchived: chat.isArchived.get(userId) || false,
            isStarred: chat.isStarred.get(userId) || false,
            isTemporary: true,
            tempUserEmail: chat.tempUserEmail
          };
        } else {
          // Regular direct chat
          const otherParticipant = chat.participants.find((p: any) => p._id.toString() !== userId);
          return {
            _id: chat._id,
            chatType: 'direct',
            participant: otherParticipant,
            lastMessage: chat.lastMessage,
            lastMessageTime: chat.lastMessageTime,
            unreadCount: chat.unreadCount.get(userId) || 0,
            isArchived: chat.isArchived.get(userId) || false,
            isStarred: chat.isStarred.get(userId) || false,
            isTemporary: false
          };
        }
      }
    });

    res.json({
      success: true,
      data: formattedChats
    });
  } catch (error) {
    console.error('Get User Chats Enhanced Error:', error);
    res.status(500).json({
      success: false,
      error: 'Failed to get chats'
    });
  }
};

// Function to convert temporary chat to regular chat when user joins
// export const convertTemporaryChatToRegular = async (newUserEmail: string, newUserId: string) => {
//   try {
//     const normalizedEmail = newUserEmail.toLowerCase();
    
//     // Find all temporary chats for this email
//     const temporaryChats = await Chat.find({
//       tempUserEmail: normalizedEmail,
//       isTemporary: true
//     });

//     for (const chat of temporaryChats) {
//       // Add new user to participants
//       chat.participants.push(new mongoose.Types.ObjectId(newUserId));
      
//       // Update maps for new user
//       chat.unreadCount.set(newUserId, chat.messages.length); // All messages are unread for new user
//       chat.isArchived.set(newUserId, false);
//       chat.isStarred.set(newUserId, false);
      
//       // Remove temporary fields
//       chat.tempUserEmail = undefined;
//       chat.tempUserName = undefined;
//       chat.isTemporary = false;
      
//       await chat.save();
//       await chat.populate('participants', 'name email avatar role');

//       // Notify the original creator that the user has joined
//       const io = getSocketInstance();
//       const originalCreator = chat.participants.find(p => p._id.toString() !== newUserId);
//       if (originalCreator) {
//         io.to(originalCreator._id.toString()).emit('temporaryChatConverted', {
//           chatId: chat._id,
//           newUser: await User.findById(newUserId).select('name email avatar role'),
//           chat: chat
//         });
//       }

//       // Notify new user about existing messages
//       io.to(newUserId).emit('newChatFromInvite', {
//         chat: chat,
//         inviterName: originalCreator?.
//       });
//     }

//     return temporaryChats.length;
//   } catch (error) {
//     console.error('Convert Temporary Chat Error:', error);
//     throw error;
//   }
// };