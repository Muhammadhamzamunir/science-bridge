import { Request, Response, NextFunction } from "express";
import { User } from "../models/userModel";
import { IPTechnology } from "../schemas/ipTechnologies";
import { ClaimedIPTechnology } from "../models/claimedIPTechnologiesModel";
import { sendEmail } from "../utils/email";
import { renderTemplate } from "../utils/template";
import { generateOtp, verifyOtp } from "../utils/otp";
import { OtpType } from "../utils/enums";

export const claimIP = async (req: any, res: Response, next: NextFunction) => {
  try {
    const userId = req.user?.userId;
    const { ipId } = req.body;

    if (!userId) {
      return res.status(400).json({
        success: false,
        message: "User ID required"
      });
    }

    if (!ipId) {
      return res.status(400).json({
        success: false,
        message: "IP Technology ID required"
      });
    }

    const user = await User.findById(userId).select('email name');
    if (!user) {
      return res.status(404).json({
        success: false,
        message: "User not found"
      });
    }

    const ipTechnology = await IPTechnology.findById(ipId).select('_id details.title university_name');
    if (!ipTechnology) {
      return res.status(404).json({
        success: false,
        message: "IP Technology not found"
      });
    }

    const existingClaim = await ClaimedIPTechnology.findOne({
      userId: userId,
      IP_id: ipId,
      isVerified: true
    });

    if (existingClaim) {
      return res.status(400).json({
        success: false,
        message: "You have already claimed this IP Technology"
      });
    }

    // Generate OTP using existing system
    const claimCode = await generateOtp(userId, OtpType.CLAIM_IP);

    // Delete any existing unverified claims for this user and IP
    await ClaimedIPTechnology.deleteMany({
      userId: userId,
      IP_id: ipId,
      isVerified: false
    });

    // Create new claim record (without storing the code)
    const claimRecord = new ClaimedIPTechnology({
      userId: userId,
      IP_id: ipId,
      isVerified: false
    });

    await claimRecord.save();

    // Send verification email
    try {
      const html = await renderTemplate('ip-claim-verification', {
        name: user.name,
        claimCode: claimCode,
        ipTitle: ipTechnology.details.title,
        universityName: ipTechnology.university_name
      });

      await sendEmail({
        to: user.email,
        subject: 'Claim IP Technology - Verification Code',
        html: html
      });

      res.status(200).json({
        success: true,
        message: "Verification code sent to your email",
        data: {
          ipTitle: ipTechnology.details.title,
          universityName: ipTechnology.university_name
        }
      });

    } catch (emailError) {
      // If email fails, delete the claim record
      await ClaimedIPTechnology.findByIdAndDelete(claimRecord._id);
      
      console.error('Email sending failed:', emailError);
      return res.status(500).json({
        success: false,
        message: "Failed to send verification email"
      });
    }

  } catch (error) {
    console.error('Claim IP error:', error);
    next(error);
  }
};

export const verifyClaimCode = async (req: any, res: Response, next: NextFunction) => {
  try {
    const userId = req.user?.userId;
    const { ipId, claimCode } = req.body;

    if (!userId) {
      return res.status(400).json({
        success: false,
        message: "User ID required"
      });
    }

    if (!ipId || !claimCode) {
      return res.status(400).json({
        success: false,
        message: "IP Technology ID and claim code are required"
      });
    }

    // Verify OTP using existing system
    const isOtpValid = await verifyOtp(userId, OtpType.CLAIM_IP, claimCode);
    
    if (!isOtpValid) {
      return res.status(400).json({
        success: false,
        message: "Invalid or expired claim code"
      });
    }

    // Find the claim record
    const claimRecord = await ClaimedIPTechnology.findOne({
      userId: userId,
      IP_id: ipId,
      isVerified: false
    });

    if (!claimRecord) {
      return res.status(400).json({
        success: false,
        message: "No pending claim found for this IP Technology"
      });
    }

    claimRecord.isVerified = true;
    await claimRecord.save();
    const ipTechnology = await IPTechnology.findById(ipId).select('_id details.title university_name url');

    res.status(200).json({
      success: true,
      message: "IP Technology claimed successfully",
      data: {
        claimedIP: {
          id: ipTechnology?._id,
          title: ipTechnology?.details.title,
          university: ipTechnology?.university_name,
          url: ipTechnology?.url,
          claimedAt: claimRecord.updatedAt
        }
      }
    });

  } catch (error) {
    console.error('Verify claim code error:', error);
    next(error);
  }
};

export const getClaimedIPs = async (req: any, res: Response, next: NextFunction) => {
  try {
    const userId = req.user?.userId;

    if (!userId) {
      return res.status(400).json({
        success: false,
        message: "User ID required"
      });
    }

    const claimedIPs = await ClaimedIPTechnology.find({
      userId: userId,
      isVerified: true
    })
    .populate('IP_id', 'url university_name image_url details.title details.licensing_contacts')
    .sort({ updatedAt: -1 });

    res.status(200).json({
      success: true,
      message: "",
      data: {
        claimedIPs: claimedIPs.map(claim => ({
          id: claim._id,
          claimedAt: claim.updatedAt,
          ipTechnology: claim.IP_id
        }))
      }
    });

  } catch (error) {
    console.error('Get claimed IPs error:', error);
    next(error);
  }
};
