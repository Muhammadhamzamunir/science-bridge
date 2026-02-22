import { model } from 'mongoose';
import { BaseDocument } from '../types/mongoose';
import bcrypt from 'bcryptjs';
import { UserRole } from '../utils/enums';
import { userSchema } from '../schemas/userSchema';

export interface IUser extends BaseDocument {
  name: string;
  email: string;
  password?: string; // Optional for OAuth users
  role: UserRole;
  location: string;
  headline?: string;
  avatar?: string;
  isVerified: boolean;
  preferences: string[];
  tier?: string;
  isDeleted?: boolean;
  isDisabled?: boolean;
  additionalEmails: string[];
  providers?: Array<{
    provider: string;
    providerAccountId: string;
  }>;
  blocks?: { user: string; scopes: string[] }[];
  comparePassword(candidatePassword: string): Promise<boolean>;
}

// Hash password before saving
userSchema.pre('save', async function(next) {
  // Skip if password not modified or not present (OAuth users)
  if (!this.isModified('password') || !this.password) {
    return next();
  }
  
  try {
    const salt = await bcrypt.genSalt(10);
    // TypeScript safety: password is guaranteed to be string here due to check above
    this.password = await bcrypt.hash(this.password as string, salt);
    next();
  } catch (error: any) {
    next(error);
  }
});
userSchema.methods.comparePassword = async function(candidatePassword: string): Promise<boolean> {
  if (!this.password) return false;
  return bcrypt.compare(candidatePassword, this.password);
};
export const User = model<IUser>('User', userSchema); 