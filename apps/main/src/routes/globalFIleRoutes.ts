import express from 'express';
import { upload } from '../middleware/upload';
import { authenticateToken } from '../middleware/auth';
import { getFiles, shareFileWithUsers, uploadFile } from '../controllers/globalFilesController';


const router = express.Router();

router.use(authenticateToken)
// FILE ROUTES
router.post('/globalfiles/upload', upload.single('file'), uploadFile);
router.get('/globalfiles/files', getFiles);
router.put('/globalfiles/file/:fileId/share', shareFileWithUsers);


export default router;
