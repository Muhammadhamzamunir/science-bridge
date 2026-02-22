import { NextFunction, Request, Response } from 'express';
import { Types } from 'mongoose';
import Licensify from '../models/licensify';
import LicensifyFolder from '../models/licensifyFolder';
import { createBatchNotification } from '../utils/notification';
import { Notification } from '../models/notification';
import { S3Service } from '../utils/s3';

// FOLDER OPERATIONS
export const createLicensifyFolder = async (req: any, res: Response) => {
  try {
    const { name, parentFolder } = req.body;
    const userId = req.user?.userId;

    if (!name) {
      return res.status(400).json({ success: false, message: "Name is required" });
    }

    const folderData: any = {
      name,
      createdBy: userId,
    };

    if (parentFolder && Types.ObjectId.isValid(parentFolder)) {
      folderData.parentFolder = parentFolder;
    }

    const newFolder = await LicensifyFolder.create(folderData);

    return res.status(201).json({
      success: true,
      message: "Folder created successfully",
      data: newFolder,
    });
  } catch (error) {
    res.status(500).json({ success: false, message: 'Error creating folder', error });
  }
};

export const getFolders = async (req: any, res: Response) => {
  try {
    const userId = req.user?.userId;
    const { parentFolder } = req.query;

    const folderQuery: any = {
      $or: [
        { createdBy: userId },
        { sharedWith: userId }
      ]
    };

    if (parentFolder && Types.ObjectId.isValid(parentFolder)) {
      folderQuery.parentFolder = parentFolder;
    } else {
      folderQuery.parentFolder = { $exists: false };
    }

    const folders = await LicensifyFolder.find(folderQuery)
      .populate('createdBy', 'name')
      .populate('sharedWith', 'name avatar')
      .sort({ createdAt: -1 });

    // Get files without folders (only at root level when no parentFolder is specified)
    let filesWithoutFolder:any = [];
    if (!parentFolder || parentFolder === 'root') {
      filesWithoutFolder = await Licensify.find({
        folder: { $exists: false },
        isLatest: true,
        $or: [
          { uploadedBy: userId },
          { sharedWith: userId }
        ]
      })
        .populate('uploadedBy', 'name')
        .populate('sharedWith', 'name avatar')
        .sort({ createdAt: -1 });
    }

    res.status(200).json({ 
      success: true, 
      data: {
        folders,
        filesWithoutFolder
      }
    });
  } catch (error) {
    res.status(500).json({ success: false, message: 'Error fetching folders', error });
  }
};

export const renameLicensifyFolder = async (req: Request, res: Response) => {
  try {
    const folderId = req.params.id;
    const { name } = req.body;

    if (!folderId || !Types.ObjectId.isValid(folderId)) {
      return res.status(400).json({ success: false, message: "Invalid folder id" });
    }
    if (!name || !String(name).trim()) {
      return res.status(400).json({ success: false, message: "Name is required" });
    }

    const updated = await LicensifyFolder.findByIdAndUpdate(
      folderId,
      { $set: { name: String(name).trim() } },
      { new: true, runValidators: true }
    );

    if (!updated) {
      return res.status(404).json({ success: false, message: "Folder not found" });
    }

    return res.status(200).json({
      success: true,
      message: "Folder renamed successfully",
      data: updated,
    });
  } catch (error) {
    res.status(500).json({ success: false, message: 'Error renaming folder', error });
  }
};

export const deleteLicensifyFolder = async (req: Request, res: Response) => {
  try {
    const folderId = req.params.id;
    if (!folderId || !Types.ObjectId.isValid(folderId)) {
      return res.status(400).json({ success: false, message: "Invalid folder id" });
    }

    // Check if folder has files
    const filesCount = await Licensify.countDocuments({ folder: folderId, isLatest: true });
    if (filesCount > 0) {
      return res.status(400).json({ 
        success: false, 
        message: "Cannot delete folder with files. Please move or delete files first." 
      });
    }

    const deleted = await LicensifyFolder.findByIdAndDelete(folderId);
    if (!deleted) {
      return res.status(404).json({ success: false, message: "Folder not found" });
    }

    return res.status(200).json({
      success: true,
      message: "Folder deleted successfully",
      data: deleted,
    });
  } catch (error) {
    res.status(500).json({ success: false, message: 'Error deleting folder', error });
  }
};

export const shareFolderWithUsers = async (req: any, res: Response) => {
  try {
    const folderId = req.params.id;
    const { userIds } = req.body;

    if (!folderId || !Types.ObjectId.isValid(folderId)) {
      return res.status(400).json({ success: false, message: "Invalid folder id" });
    }

    const validUserIds = Array.isArray(userIds) 
      ? userIds.filter(id => Types.ObjectId.isValid(id))
      : [];

    const updated = await LicensifyFolder.findByIdAndUpdate(
      folderId,
      { 
        sharedWith: validUserIds,
        isShared: validUserIds.length > 0 
      },
      { new: true }
    ).populate('sharedWith', 'name');
    if (!updated) {
      return res.status(404).json({ success: false, message: "Folder not found" });
    }
    const priorNotifs = await Notification.find({
      sender: req?.user?.userId,
      "metadata.licensifyFolderId": String(updated?._id),
    }).select("userId");

    const already = new Set<string>();
    for (const n of priorNotifs) {
      for (const uid of (n.userId ?? [])) already.add(String(uid));
    }
    
    const recipientsToNotify = validUserIds
      .map(String)
      .filter((id) => !already.has(id));
        if (recipientsToNotify.length) {
        await createBatchNotification("shared a licensify folder with you", {
        userId: recipientsToNotify,
        sender: req?.user?.userId,
        metadata: {
          type: "licensifyFolder:share",
          licensifyFolderId: (updated._id as Types.ObjectId).toString(),
          name: updated.name,
          parentFolderId: (updated as any).parentFolder?.toString?.(),
        },
        isSystem: false,
      });
    }

    if (!updated) {
      return res.status(404).json({ success: false, message: "Folder not found" });
    }

    // Also update all files in the folder to inherit the sharing
    await Licensify.updateMany(
      { folder: folderId },
      { sharedWith: validUserIds }
    );

    return res.status(200).json({
      success: true,
      message: "Folder and all its files shared successfully",
      data: updated,
    });
  } catch (error) {
    res.status(500).json({ success: false, message: 'Error sharing folder', error });
  }
};

// FILE OPERATIONS
export const uploadFile = async (req: any, res: Response) => {
  try {
    const { sharedWith, label, folderId } = req.body;
    const file = req.file;
    const userId = req.user?.userId;

    if (!file) {
      return res.status(400).json({ success: false, message: 'No file uploaded' });
    }

    // upload to S3
    const result = await S3Service.uploadFile(file, 'private', 'licensify');
    const fileUrl = result.url;
    const fileKey = result.key;

    const fileData: any = {
      name: file.originalname,
      label: label || file.originalname,
      filePath: fileUrl,
      fileKey: fileKey,
      mimeType: file.mimetype,
      size: file.size,
      uploadedBy: userId,
      version: 1,
      isLatest: true
    };

    // Handle folder assignment and sharing
    if (folderId && Types.ObjectId.isValid(folderId)) {
      // Verify folder exists and user has access
      const folder = await LicensifyFolder.findOne({
        _id: folderId,
        $or: [
          { createdBy: userId },
          { sharedWith: userId }
        ]
      });

      if (!folder) {
        return res.status(404).json({ success: false, message: 'Folder not found or access denied' });
      }

      fileData.folder = folderId;
      // Inherit folder sharing settings
      fileData.sharedWith = folder.sharedWith || [];
    } else {
      // File without folder - use provided sharing or empty array
      fileData.sharedWith = sharedWith ? JSON.parse(sharedWith) : [];
    }

    const newFile = await Licensify.create(fileData);

    res.status(201).json({ success: true, message: 'File uploaded successfully', data: newFile });
  } catch (error) {
    res.status(500).json({ success: false, message: 'Upload failed', error });
  }
};

export const uploadNewVersion = async (req: any, res: Response) => {
  try {
    const { fileId } = req.params;
    const file = req.file;
    const userId = req.user?.userId;

    if (!file) {
      return res.status(400).json({ success: false, message: 'No file uploaded' });
    }

    if (!fileId || !Types.ObjectId.isValid(fileId)) {
      return res.status(400).json({ success: false, message: 'Valid file ID is required' });
    }

    // Find the current latest version
    const currentFile = await Licensify.findOne({ 
      _id: fileId, 
      isLatest: true,
      $or: [
        { uploadedBy: userId },
        { sharedWith: userId }
      ]
    });

    if (!currentFile) {
      return res.status(404).json({ success: false, message: 'File not found or access denied' });
    }
    // upload to S3
    const result = await S3Service.uploadFile(file, 'private', 'licensify');
    const fileUrl = result.url;
    const fileKey = result.key;

    // Mark current version as not latest
    await Licensify.findByIdAndUpdate(fileId, { isLatest: false });

    // Create new version
    const newVersionData: any = {
      name: file.originalname,
      label: currentFile.label,
      filePath: fileUrl,
      fileKey: fileKey,
      mimeType: file.mimetype,
      size: file.size,
      uploadedBy: userId,
      sharedWith: currentFile.sharedWith,
      version: currentFile.version + 1,
      isLatest: true,
      originalFile: currentFile.originalFile || currentFile._id
    };

    // Include folder if it exists
    if (currentFile.folder) {
      newVersionData.folder = currentFile.folder;
    }

    const newVersion = await Licensify.create(newVersionData);

    res.status(201).json({ 
      success: true, 
      message: 'New version uploaded successfully', 
      data: newVersion 
    });
  } catch (error) {
    res.status(500).json({ success: false, message: 'Version upload failed', error });
  }
};

export const getFilesInFolder = async (req: any, res: Response) => {
  try {
    const { folderId } = req.params;
    const userId = req.user?.userId;
    const page = Math.max(parseInt(String(req.query.page ?? 1), 10) || 1, 1);
    const limit = Math.min(Math.max(parseInt(String(req.query.limit ?? 20), 10) || 20, 1), 100);
    const skip = (page - 1) * limit;

    if (!folderId || !Types.ObjectId.isValid(folderId)) {
      return res.status(400).json({ success: false, message: 'Valid folder ID is required' });
    }

    // Verify folder access
    const folder = await LicensifyFolder.findOne({
      _id: folderId,
      $or: [
        { createdBy: userId },
        { sharedWith: userId }
      ]
    });

    if (!folder) {
      return res.status(404).json({ success: false, message: 'Folder not found or access denied' });
    }

    const accessibleUserIds = [folder.createdBy, ...folder.sharedWith];

    // Get files in folder (only latest versions)
    const files = await Licensify.find({ 
      folder: folderId, 
      isLatest: true,
       $or: [
        { uploadedBy: accessibleUserIds },
        { sharedWith: userId }
      ]
    })
      .populate('uploadedBy', 'name')
      .populate('sharedWith', 'name avatar role headline')
      .sort({ createdAt: -1 })
      .skip(skip)
      .limit(limit);

    const totalFiles = await Licensify.countDocuments({ 
      folder: folderId, 
      isLatest: true 
    });

    res.status(200).json({
      success: true,
      data: {
        folder,
        files,
        pagination: {
          page,
          limit,
          total: totalFiles,
          totalPages: Math.ceil(totalFiles / limit),
          hasNext: skip + files.length < totalFiles,
          hasPrev: page > 1
        }
      }
    });
  } catch (error) {
    res.status(500).json({ success: false, message: 'Error fetching files', error });
  }
};

export const getFileVersions = async (req: any, res: Response) => {
  try {
    const { fileId } = req.params;
    const userId = req.user?.userId;

    if (!fileId || !Types.ObjectId.isValid(fileId)) {
      return res.status(400).json({ success: false, message: 'Valid file ID is required' });
    }

    // Find the original file to get the base reference
    const currentFile = await Licensify.findOne({
      _id: fileId,
      $or: [
        { uploadedBy: userId },
        { sharedWith: userId }
      ]
    });

    if (!currentFile) {
      return res.status(404).json({ success: false, message: 'File not found or access denied' });
    }

    // Get all versions of this file
    const originalFileId = currentFile.originalFile || currentFile._id;
    const versions = await Licensify.find({
      $or: [
        { _id: originalFileId },
        { originalFile: originalFileId }
      ]
    })
      .populate('uploadedBy', 'name')
      .sort({ version: -1 });

    res.status(200).json({
      success: true,
      data: versions
    });
  } catch (error) {
    res.status(500).json({ success: false, message: 'Error fetching file versions', error });
  }
};

// Only allow sharing files that are not in folders (files in folders inherit folder sharing)
export const shareFileWithUsers = async (req: any, res: Response) => {
  try {
    const { fileId } = req.params;
    const { userIds } = req.body;

    if (!Array.isArray(userIds)) {
      return res.status(400).json({ success: false, message: 'userIds must be an array' });
    }

    const validUserIds = userIds.filter(id => Types.ObjectId.isValid(id));

    // Find the file first
    const currentFile = await Licensify.findById(fileId);
    if (!currentFile) {
      return res.status(404).json({ success: false, message: 'File not found' });
    }

    // Check if file is in a folder - if so, don't allow direct file sharing
    if (currentFile.folder) {
      return res.status(400).json({ 
        success: false, 
        message: 'Cannot share files that are in folders. Share the folder instead to share all its files.' 
      });
    }

    // Update all versions of the file (only for files without folders)
    const originalFileId = currentFile.originalFile || currentFile._id;
    
    await Licensify.updateMany(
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
      "metadata.licensifyId": String(currentFile._id),
      "metadata.type": "licensify:share",
    }).select("userId");
    
    

    const already = new Set<string>();
    for (const n of priorNotifs) {
      for (const uid of (n.userId ?? [])) already.add(String(uid));
    }
    const recipientsToNotify = validUserIds
      .map(String)
      .filter((id) => !already.has(id));
        if (recipientsToNotify.length) {
        await createBatchNotification("shared a licensify file with you", {
        userId: recipientsToNotify,
        sender: req?.user?.userId,
        metadata: {
          type: "licensify:share",
          licensifyId: String(currentFile._id),
          name: currentFile.name,
          label: currentFile.label,
        },
        isSystem: false,
      });
    }

    const updatedFile = await Licensify.findById(fileId).populate('sharedWith', 'name');

    res.status(200).json({
      success: true,
      message: 'File sharing updated successfully',
      data: updatedFile
    });
  } catch (error) {
    res.status(500).json({ success: false, message: 'Error updating file sharing', error });
  }
};

// New endpoint to get files without folders
export const getFilesWithoutFolder = async (req: any, res: Response) => {
  try {
    const userId = req.user?.userId;
    const page = Math.max(parseInt(String(req.query.page ?? 1), 10) || 1, 1);
    const limit = Math.min(Math.max(parseInt(String(req.query.limit ?? 20), 10) || 20, 1), 100);
    const skip = (page - 1) * limit;

    // Get files without folder (only latest versions)
    const files = await Licensify.find({ 
      folder: { $exists: false },
      isLatest: true,
      $or: [
        { uploadedBy: userId },
        { sharedWith: userId }
      ] 
    })
      .populate('uploadedBy', 'name')
      .populate('sharedWith', 'name avatar role headline')
      .sort({ createdAt: -1 })
      .skip(skip)
      .limit(limit);

    const totalFiles = await Licensify.countDocuments({ 
      folder: { $exists: false },
      isLatest: true,
      $or: [
        { uploadedBy: userId },
        { sharedWith: userId }
      ]
    });

    res.status(200).json({
      success: true,
      data: {
        files,
        pagination: {
          page,
          limit,
          total: totalFiles,
          totalPages: Math.ceil(totalFiles / limit),
          hasNext: skip + files.length < totalFiles,
          hasPrev: page > 1
        }
      }
    });
  } catch (error) {
    res.status(500).json({ success: false, message: 'Error fetching files', error });
  }
};


  export const getFile = async (req: any, res: Response) => {
    try {
      const { fileId } = req.params;
      const userId = req.user?.userId;

      if (!fileId) {
        return res.status(400).json({ success: false, message: 'File ID is required' });
      }

      const file = await Licensify.findOne({ 
        _id: fileId,
        $or: [
          { uploadedBy: userId },
          { sharedWith: userId }
        ]
      })
      .populate('uploadedBy', 'name')
      .populate('sharedWith', 'name avatar role headline');

      if (!file) {
        return res.status(404).json({ success: false, message: 'File not found or access denied' });
      }

      res.status(200).json({ success: true, data: file });
    } catch (error) {
      res.status(500).json({ success: false, message: 'Error fetching file', error });
    }
  }
