import express from 'express';
import { upload } from '../middleware/upload';
import { authenticateToken } from '../middleware/auth';
import { enforceUsageLimit, UsageFeature } from '../middleware/subscriptionLimits';
import { 
  createEquitableFolder, 
  deleteEquitableFolder, 
  getFilesInFolder, 
  getFileVersions, 
  getFolders, 
  renameEquitableFolder, 
  shareFileWithUsers, 
  shareFolderWithUsers, 
  uploadFile, 
  uploadNewVersion,
  getFilesWithoutFolder
} from '../controllers/equitableController';

const router = express.Router();

router.use(authenticateToken);

// FOLDER ROUTES
router.post('/equitable/folder', enforceUsageLimit(UsageFeature.EQUITABLE_FOLDERS), createEquitableFolder);
router.get('/equitable/folders', getFolders);
router.put('/folder/:id', renameEquitableFolder);
router.delete('/equitable/folder/:id', deleteEquitableFolder);
router.put('/equitable/folder/:id/share', shareFolderWithUsers);

// FILE ROUTES
router.post('/equitable/upload', enforceUsageLimit(UsageFeature.EQUITABLE_FILES), upload.single('file'), uploadFile);
router.post('/equitable/file/:fileId/version', upload.single('file'), uploadNewVersion);
router.get('/equitable/folder/:folderId/files', getFilesInFolder);
router.get('/equitable/file/:fileId/versions', getFileVersions);
router.put('/equitable/file/:fileId/share', shareFileWithUsers);

// NEW ROUTE - Get files without folders
router.get('/equitable/files-without-folder', getFilesWithoutFolder);

export default router;

