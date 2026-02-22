import { Request, Response, NextFunction } from 'express';
import { UserRole } from '../utils/enums';
import { ValidationError } from '../utils/errors';


export const validateSignup = (req: Request, res: Response, next: NextFunction) => {
  const errors: ValidationError[] = [];
  const { name, email, password, role, location } = req.body;

  // Validate name
  if (!name || name.trim().length < 2) {
    errors.push({ field: 'name', message: 'Name must be at least 2 characters long' });
  }

  // Validate email
  const emailRegex = /^\w+([.-]?\w+)*@\w+([.-]?\w+)*(\.\w{2,3})+$/;
  if (!email || !emailRegex.test(email)) {
    errors.push({ field: 'email', message: 'Please provide a valid email address' });
  }

  // Validate password
  if (!password || password.length < 6) {
    errors.push({ field: 'password', message: 'Password must be at least 6 characters long' });
  }

  // Validate role
  if (!role || !Object.values(UserRole).includes(role as UserRole)) {
    errors.push({ field: 'role', message: 'Please provide a valid role' });
  }

  // Validate location
  if (!location || location.trim().length < 2) {
    errors.push({ field: 'location', message: 'Location must be at least 2 characters long' });
  }

  if (errors.length > 0) {
    return res.status(400).json({ success: false, errors });
  }

  next();
}; 