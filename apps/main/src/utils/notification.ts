import { Types } from "mongoose";
import { Notification } from "../models/notification";


export const createNotification = async (
  message: string,
  {
    userId,
    sender,
    metadata = {},
    isSystem = false,
  }: {
    userId?: Types.ObjectId|string;
    sender?: Types.ObjectId | string;
    metadata?: Record<string, any>;
    isSystem?: boolean;
  }
) => {
  const notification = new Notification({
    userId,
    sender,
    message,
    metadata,
    isSystem,
  });

  await notification.save();
  return notification;
};

export const createBatchNotification = async (
  message: string,
  {
    userId = [],
    sender,
    metadata = {},
    isSystem = false,
  }: {
    userId?: Types.ObjectId[] | string[];
    sender?: Types.ObjectId | string;
    metadata?: Record<string, any>;
    isSystem?: boolean;
  }
) => {
  const notification = new Notification({
    userId,
    sender,
    message,
    metadata,
    isSystem,
  });

  await notification.save();
  return notification;
};
