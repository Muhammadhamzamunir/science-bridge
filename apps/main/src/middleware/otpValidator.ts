import { Request, Response, NextFunction } from 'express';
import { body, validationResult } from 'express-validator';

export const validateOtpVerification = [
  body('email')
    .notEmpty()
    .withMessage('email is required'),
  
  body('otp')
    .notEmpty()
    .withMessage('OTP is required')
    .isLength({ min: 5, max: 6 })
    .withMessage('OTP must be 5 or 6 digits')
    .isNumeric()
    .withMessage('OTP must contain only numbers'),

  (req: Request, res: Response, next: NextFunction) => {
    const errors = validationResult(req);
    if (!errors.isEmpty()) {
      return res.status(400).json({
        success: false,
        error: 'Validation failed',
        details: errors.array()
      });
    }
    next();
  }
];

export const validateResendOtp = [
  body('email')
    .notEmpty()
    .withMessage('email is required'),

  (req: Request, res: Response, next: NextFunction) => {
    const errors = validationResult(req);
    if (!errors.isEmpty()) {
      return res.status(400).json({
        success: false,
        error: 'Validation failed',
        details: errors.array()
      });
    }
    next();
  }
];
