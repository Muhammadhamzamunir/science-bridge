import { Request, Response, NextFunction } from 'express';
import { ValidationError } from '../utils/errors';

export const validateChangePassword = (req: Request, res: Response, next: NextFunction) => {
  const errors: ValidationError[] = [];
  const { currentPassword, newPassword } = req.body;


  if (!currentPassword || !currentPassword.trim()) {
    errors.push({ field: 'password', message: 'Current Password is required' });
  }

  if (!newPassword || !newPassword.trim()) {
    errors.push({ field: 'password', message: 'New Password is required' });
  }


  if (errors.length > 0) {
    return res.status(400).json({ success: false, errors });
  }

  next();
}; 