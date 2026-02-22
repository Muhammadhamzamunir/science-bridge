import jwt, { SignOptions, Secret } from 'jsonwebtoken';
import { IUser } from '../models/userModel';
import dotenv from "dotenv";
import path from 'path';

dotenv.config({ path: path.resolve(__dirname, "../../../../.env") });

const JWT_SECRET = process.env.JWT_SECRET as Secret;
const JWT_EXPIRES_IN = process.env.JWT_EXPIRES_IN;

if (!JWT_SECRET) {
  throw new Error('Missing environment variable: JWT_SECRET');
}

export interface TokenPayload {
  userId: string;
  email: string;
  role: string;
  iat?: number;
  exp?: number;
}

export const generateToken = (user: IUser): string => {
  const payload: TokenPayload = {
    userId: user.id.toString(),
    email: user.email,
    role: user.role
  };

  return jwt.sign(payload, JWT_SECRET, {
    expiresIn: JWT_EXPIRES_IN as jwt.SignOptions['expiresIn']
  });
};

export const verifyToken = (token: string): TokenPayload => {
  try {
    const decoded = jwt.verify(token, JWT_SECRET) as TokenPayload;
    if (decoded.exp && decoded.exp < Date.now() / 1000) {
      throw new Error('Token has expired');
    }
    return decoded;
  } catch (error) {
    if (error instanceof Error) {
      throw new Error(error.message === 'jwt expired' ? 'Token has expired' : 'Invalid token');
    }
    throw new Error('Invalid token');
  }
}; 