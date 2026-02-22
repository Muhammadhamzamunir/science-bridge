import express from 'express';
import { upload } from '../middleware/upload';
import { authenticateToken } from '../middleware/auth';
import { enforceUsageLimit, UsageFeature } from '../middleware/subscriptionLimits';
import { 
  createLicensifyFolder, 
  deleteLicensifyFolder, 
  getFilesInFolder, 
  getFileVersions, 
  getFolders, 
  renameLicensifyFolder, 
  shareFileWithUsers, 
  shareFolderWithUsers, 
  uploadFile, 
  uploadNewVersion,
  getFilesWithoutFolder,
  getFile
} from '../controllers/licensifyController';

const router = express.Router();

router.use(authenticateToken);

// FOLDER ROUTES
router.post('/licensify/folder', enforceUsageLimit(UsageFeature.LICENSIFY_FOLDERS), createLicensifyFolder);
router.get('/licensify/folders', getFolders);
router.put('/licensify/:id', renameLicensifyFolder);
router.delete('/licensify/folder/:id', deleteLicensifyFolder);
router.put('/licensify/folder/:id/share', shareFolderWithUsers);

// FILE ROUTES
router.post('/licensify/upload', enforceUsageLimit(UsageFeature.LICENSIFY_FILES), upload.single('file'), uploadFile);
router.post('/licensify/file/:fileId/version', upload.single('file'), uploadNewVersion);
router.get('/licensify/folder/:folderId/files', getFilesInFolder);
router.get('/licensify/file/:fileId/versions', getFileVersions);
router.put('/licensify/file/:fileId/share', shareFileWithUsers);
router.get('/licensify/file/:fileId', getFile);
// NEW ROUTE - Get files without folders
router.get('/licensify/files-without-folder', getFilesWithoutFolder);

export default router;
