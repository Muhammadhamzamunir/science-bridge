import { Response, NextFunction } from 'express';
import { OtpType } from '../utils/enums';
import { verifyOtpOnly } from '../utils/otp';
import { User } from '../models/userModel';

export const requireAdditionalEmailOtp = async (req: any, res: Response, next: NextFunction) => {
  try {
    const userId = req.user?.userId;
    const { email, otp } = req.body || {};
    if (!userId) return res.status(401).json({ success: false, message: 'Unauthorized' });
    if (!email || !otp) {
      return res.status(400).json({ success: false, message: 'email and otp are required' });
    }
    const user = await User.findById(userId);
    if (!user) return res.status(404).json({ success: false, message: 'User not found' });

    const ok = await verifyOtpOnly(userId, OtpType.ADDITIONAL_EMAIL, otp);
    if (!ok) {
      return res.status(400).json({ success: false, message: 'Invalid or expired OTP' });
    }
    next();
  } catch (err: any) {
    return res.status(500).json({ success: false, message: err.message || 'OTP verification failed' });
  }
};
