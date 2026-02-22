// src/utils/otp.util.ts
import { OtpModel } from '../models/Otp';
import { OtpType } from './enums';
import crypto from 'crypto';

/**
 * Generate OTP and store it in DB
 */
export const generateOtp = async (
  userId: string,
  type: OtpType,
  length = 5,
  targetEmail?: string
): Promise<string> => {
  const otp = crypto.randomInt(10000, 99999).toString().padStart(length, '0');
  const expiresAt = new Date(Date.now() + 30 * 60 * 1000); // 30 minutes

  // Remove any old OTP for same user & type & (if provided) same targetEmail only
  const deleteQuery: any = { userId, type };
  if (targetEmail) deleteQuery.targetEmail = targetEmail.toLowerCase();
  await OtpModel.deleteMany(deleteQuery);

  // Save new OTP with optional targetEmail
  await OtpModel.create({ userId, otp, type, expiresAt, targetEmail: targetEmail?.toLowerCase() });

  return otp;
};

/**
 * Verify OTP from DB
 */
export const verifyOtp = async (
  userId: string,
  type: OtpType,
  otp: string,
  targetEmail?: string
): Promise<boolean> => {
  const query: any = { userId, type, otp };
  if (targetEmail) query.targetEmail = targetEmail.toLowerCase();
  const record = await OtpModel.findOne(query);

  if (!record) return false;
  if (record.expiresAt < new Date()) return false;

  // OTP valid → delete to prevent reuse
  await OtpModel.deleteOne({ _id: record._id });

  return true;
};

export const verifyOtpOnly = async (
  userId: string,
  type: OtpType,
  otp: string,
  targetEmail?: string
): Promise<boolean> => {
  const query: any = { userId, type, otp };
  if (targetEmail) query.targetEmail = targetEmail.toLowerCase();
  const record = await OtpModel.findOne(query);

  if (!record) return false;
  if (record.expiresAt < new Date()) return false;


  return true;
};
