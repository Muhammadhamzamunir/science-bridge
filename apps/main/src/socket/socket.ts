import { Server } from 'socket.io';
import { Server as HttpServer } from 'http';
import jwt from 'jsonwebtoken';

let io: Server;

const connectedUsers = new Map<string, string>(); // userId -> socketId
const APP_URL = process.env.APP_URL || 'http://localhost:5173'

export const initializeSocket = (server: HttpServer) => {
  io = new Server(server, {
    cors: {
      origin: APP_URL,
      methods: ["GET", "POST"],
      credentials: true
    }
  });

  // Socket authentication middleware
  io.use((socket:any, next) => {
    try {
      const token = socket.handshake.auth.token;
      
      if (!token) {
        return next(new Error('Authentication error'));
      }

      const decoded = jwt.verify(token, process.env.JWT_SECRET || 'your-secret-key') as any;
      socket.userId = decoded.userId;
      next();
    } catch (err) {
      next(new Error('Authentication error'));
    }
  });

  io.on('connection', (socket: any) => {
    console.log(`User ${socket.userId} connected with socket ${socket.id}`);
    
    // Store user connection
    connectedUsers.set(socket.userId, socket.id);
    socket.join(socket.userId); // Join room with user ID

    // Emit online status to other users
    socket.broadcast.emit('userOnline', {
      userId: socket.userId,
      isOnline: true
    });

    // Handle typing indicators
    socket.on('typing', (data: { chatId: string, receiverId: string }) => {
      socket.to(data.receiverId).emit('userTyping', {
        chatId: data.chatId,
        userId: socket.userId,
        isTyping: true
      });
    });

    socket.on('stopTyping', (data: { chatId: string, receiverId: string }) => {
      socket.to(data.receiverId).emit('userTyping', {
        chatId: data.chatId,
        userId: socket.userId,
        isTyping: false
      });
    });

    // Handle message delivery status
    socket.on('messageDelivered', (data: { messageId: string, senderId: string }) => {
      socket.to(data.senderId).emit('messageStatusUpdate', {
        messageId: data.messageId,
        status: 'delivered'
      });
    });

    socket.on('messageRead', (data: { messageId: string, senderId: string }) => {
      socket.to(data.senderId).emit('messageStatusUpdate', {
        messageId: data.messageId,
        status: 'read'
      });
    });

    // Handle joining chat rooms
    socket.on('joinChat', (chatId: string) => {
      socket.join(`chat_${chatId}`);
    });

    socket.on('leaveChat', (chatId: string) => {
      socket.leave(`chat_${chatId}`);
    });

    // Handle disconnect
    socket.on('disconnect', () => {
      console.log(`User ${socket.userId} disconnected`);
      connectedUsers.delete(socket.userId);
      
      // Emit offline status to other users
      socket.broadcast.emit('userOffline', {
        userId: socket.userId,
        isOnline: false,
        lastSeen: new Date()
      });
    });

    // Handle errors
    socket.on('error', (error: Error) => {
      console.error('Socket error:', error);
    });
  });

  return io;
};

export const getSocketInstance = (): Server => {
  if (!io) {
    throw new Error('Socket not initialized');
  }
  return io;
};

export const isUserOnline = (userId: string): boolean => {
  return connectedUsers.has(userId);
};

export const getUserSocketId = (userId: string): string | undefined => {
  return connectedUsers.get(userId);
};

export const emitToUser = (userId: string, event: string, data: any) => {
  const socketId = connectedUsers.get(userId);
  if (socketId && io) {
    io.to(socketId).emit(event, data);
  }
};

export const emitToChat = (chatId: string, event: string, data: any) => {
  if (io) {
    io.to(`chat_${chatId}`).emit(event, data);
  }
};