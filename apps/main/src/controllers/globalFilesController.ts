import { Response } from "express";
import GlobalFile from "../models/globalFile";
import { Types } from "mongoose";
import { createBatchNotification } from "../utils/notification";
import { Notification } from "../models/notification";
import { S3Service } from "../utils/s3";



export const uploadFile = async (req: any, res: Response) => {
  try {
    const { sharedWith, label, type } = req.body;
    const file = req.file;
    const userId = req.user?.userId;

    if (!file) {
      return res.status(400).json({ success: false, message: 'No file uploaded' });
    }

    // upload to S3
    const result = await S3Service.uploadFile(file, 'private', 'global-files');
    const fileUrl = result.url;
    const fileKey = result.key;

    const newFile = await GlobalFile.create({
      name: file.originalname,
      label: label || file.originalname,
      filePath: fileUrl,
      fileKey: fileKey,
      mimeType: file.mimetype,
      size: file.size,
      uploadedBy: userId,
      type: type,
      sharedWith: sharedWith ? JSON.parse(sharedWith) : [],
    });

    res.status(201).json({ success: true, message: 'File uploaded successfully', data: newFile });
  } catch (error) {
    res.status(500).json({ success: false, message: 'Upload failed', error });
  }
};


export const getFiles = async (req: any, res: Response) => {
  try {
    const userId = req.user?.userId;

    const files = await GlobalFile.find({ 
      $or: [
        { uploadedBy: userId },
        { sharedWith: userId }
      ]
    })
      .populate('uploadedBy', 'name')
      .populate('sharedWith', 'name avatar role headline')
      .sort({ createdAt: -1 })

    res.status(200).json({
      success: true,
      data: {
        files,
      }
    });
  } catch (error) {
    res.status(500).json({ success: false, message: 'Error fetching files', error });
  }
};



export const shareFileWithUsers = async (req: any, res: Response) => {
  try {
    const { fileId } = req.params;
    const { userIds } = req.body;

    if (!Array.isArray(userIds)) {
      return res.status(400).json({ success: false, message: 'userIds must be an array' });
    }

    const validUserIds = userIds.filter(id => Types.ObjectId.isValid(id));

    // Update all versions of the file
    const currentFile = await GlobalFile.findById(fileId);
    if (!currentFile) {
      return res.status(404).json({ success: false, message: 'File not found' });
    }

    const originalFileId = currentFile._id;
    
    await GlobalFile.updateMany(
      {
        $or: [
          { _id: originalFileId },
          { originalFile: originalFileId }
        ]
      },
      { sharedWith: validUserIds }
    );
    const priorNotifs = await Notification.find({
      sender: req?.user?.userId,
      "metadata.globalFileId": String(currentFile._id),
    }).select("userId");

    const already = new Set<string>();
    for (const n of priorNotifs) {
      for (const uid of (n.userId ?? [])) already.add(String(uid));
    }
    const recipientsToNotify = validUserIds
      .map(String)
      .filter((id) => !already.has(id));
        if (recipientsToNotify.length) {
        await createBatchNotification(`shared a global ${currentFile?.type} file with you`, {
        userId: recipientsToNotify,
        sender: req.user?.userId,
        metadata: {
          type: currentFile?.type,
          globalFileId: String(currentFile._id),
          name: currentFile.name,
          label: currentFile.label,
        },
        isSystem: false,
      });
    }

    const updatedFile = await GlobalFile.findById(fileId).populate('sharedWith', 'name');

    res.status(200).json({
      success: true,
      message: 'File sharing updated successfully',
      data: updatedFile
    });
  } catch (error) {
    res.status(500).json({ success: false, message: 'Error updating file sharing', error });
  }
};