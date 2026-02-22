import express from 'express';
import { contactUs } from '../controllers/landingPageController';
const router = express.Router();

router.post('/contact-us', contactUs);

export default router;