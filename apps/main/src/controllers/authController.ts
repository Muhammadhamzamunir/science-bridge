import { Request, Response } from 'express';
import { User, IUser } from '../models/userModel';
import { generateToken } from '../utils/jwt';
import { generateOtp, verifyOtp, verifyOtpOnly } from '../utils/otp';
import { sendEmail } from '../utils/email';
import { renderTemplate } from '../utils/template';
import { OtpType, UserRole } from '../utils/enums';
import { ObjectId, Types } from 'mongoose';
import { getSubscriptionSummary, SubscriptionSummary } from '../services/subscriptionService';

interface UserResponse extends Omit<IUser, 'password' | 'comparePassword'> {
  password?: string;
  subscription?: SubscriptionSummary;
}

export const signup = async (req: Request, res: Response) => {
  try {
    const { name, email, password, role, location } = req.body;

    const existingUser = await User.findOne({ email });
    if (existingUser) {
      return res.status(400).json({
        success: false,
        message: 'Email Already Registered-This email is already associated with an account.'
      });
    }
    const user = new User({
      name,
      email,
      password,
      role,
      location
    });

    const savedUser = await user.save();
    const userIdStr = (savedUser._id as Types.ObjectId).toString();
    const otp = await generateOtp(userIdStr, OtpType.SIGNUP);
    const confirmLink = `${process.env.API_URL}/auth/verify-otp-register-link/${user.email}/${otp}`
    const emailHtml = await renderTemplate('otp-verification', {
      name,
      otp,
      confirmLink
    });

    await sendEmail({
      to: email,
      subject: 'Verify Your Email - ScienceBridge',
      html: emailHtml
    });

    res.status(200).json({
      success: true,
      message: 'OTP Sent-Please check your email inbox (including spam folder) for the OTP.',
      data: {name: savedUser?.name , email: savedUser?.email}
    });
  } catch (error: any) {
    console.error('Signup error:', error);
    res.status(500).json({
      success: false,
      message: error.message || 'An error occurred during registration'
    });
  }
};

export const addPreferences = async (req: Request, res: Response) => {
  try {
    const { preferences,email } = req.body;
    if (!Array.isArray(preferences)) {
      return res.status(400).json({
        success: false,
        message: "preferences must be an array of strings",
      });
    }
    // const userId = (req as any)?.user?.userId;
    const clean: string[] = preferences
    .map((s: string) => s.trim())
    .filter(Boolean);
    const updated = await User.findOneAndUpdate(
      { email: email },
      { $set: { preferences: clean } }, 
      { new: true, runValidators: true }
    ).select("-password");

    if (!updated) {
      return res.status(404).json({ success: false, message: "User not found" });
    }

    return res.status(200).json({
      success: true,
      message: "Preferences saved",
      data: { user: updated },
    });
  } catch (err: any) {
    console.error("upsertPreferences error:", err);
    return res.status(500).json({
      success: false,
      message: err.message || "Failed to save preferences",
    });
  }
};



export const login = async (req: Request, res: Response) => {
  try {
    const { email, password } = req.body;

    const user = await User.findOne({ email }).select('+password');
    // commented this section for testing.
    if (!user) {
      return res.status(400).json({
        success: false,
        error: 'Invalid credentials'
      });
    }
    if (user.isDeleted) {
      return res.status(400).json({
        success: false,
        error: 'Unable to login-User no longer exists.'
      });
    }
    if (user.isDisabled) {
      return res.status(403).json({
        success: false,
        error: 'Unable to login-Your account is temporarily disabled by our team for violating our platform policies. If you think we made a mistake contact at support@sciencebridgeglobal.com'
      });
    }
     if(!user?.isVerified){
      return res.status(400).json({
        success: false,
        error: 'user is not verified, check email for verification'
      });
    }

    // Verify password
    const isPasswordValid = await user.comparePassword(password);
    if (!isPasswordValid) {
      return res.status(400).json({
        success: false,
        error: 'Invalid credentials-Please check your email and password.'
      });
    }

    const token = generateToken(user);
    const subscription = await getSubscriptionSummary(user.id);

    const userResponse: UserResponse = user.toObject();
    delete userResponse.password;
    (userResponse as any).subscription = subscription;

    res.json({
      success: true,
      message: 'Login Successful-Welcome back!',
      data: {
        user: userResponse,
        token,
        subscription
      }
    });
  } catch (error: any) {
    res.status(500).json({
      success: false,
      error: error.message || 'An error occurred during login'
    });
  }
  
};


export const getMe = async (req: any, res: Response) => {
  try {
    const existingUser:any = await User.findById(req.user?.userId);
    if (!existingUser) {
      return res.status(404).json({
        success: false,
        error: 'User does not exist'
      });
    }

    const { password, ...rest } = existingUser.toObject();
    const subscription = await getSubscriptionSummary(existingUser._id.toString());

    res.status(200).json({
      success: true,
      message: '',
      data: {
        ...rest,
        subscription
      }
    });
  } catch (error: any) {
    res.status(500).json({
      success: false,
      error: error.message || 'An error occurred while getting user data'
    });
  }
};

export const changePassword = async (req: any, res: Response) => {
  try {
    const { currentPassword,newPassword } = req.body;

    const existingUser = await User.findById(req.user?.userId);
    if (!existingUser) {
      return res.status(404).json({
        success: false,
        message: 'User does not exist'
      });
    }

     const isCurrentPasswordValid = await existingUser.comparePassword(currentPassword);
     if(!isCurrentPasswordValid){
        return res.status(400).json({
        success: false,
        message: 'Incorrect Password-The current password you entered is incorrect.'
      });
     }

     existingUser.password = newPassword;
     await existingUser.save()

    res.status(200).json({
      success: true,
      message: 'Password Changed-Your password has been successfully updated.',
      data: null
    });
  } catch (error: any) {
    res.status(500).json({
      success: false,
      message: error.message || 'An error occurred while changing password'
    });
  }
};

export const verifyUserOtp = async (req: Request, res: Response) => {
  try {
    const { email, otp, type } = req.body;
    if (!email || !otp || !type) {
      return res.status(400).json({ success: false, message: 'Email, Type and OTP are required' });
    }
    const user = await User.findOne({ email });
    if (!user) {
      return res.status(400).json({ success: false, message: 'user donot exist' });
    }
    const ok = await verifyOtpOnly((user._id as Types.ObjectId).toString(), type, otp);
    console.log('ok')
    res.status(200).json({
      success:true,
      isValid:true,
      message:''
    })
   
  } catch (error: any) {
    res.status(500).json({
      success: false,
      message: error.message || 'An error occurred during OTP verification'
    });
  }
};



export const verifyOtpAndRegister = async (req: Request, res: Response) => {
  try {
    const { email, otp } = req.body;
    if (!email || !otp) {
      return res.status(400).json({ success: false, message: 'Email and OTP are required' });
    }
    const user = await User.findOne({ email });
    if (!user) {
      return res.status(400).json({ success: false, message: 'user donot exist' });
    }
    if (user.isVerified) {
      return res.status(200).json({ success: true, message: 'Account already verified' });
    }
    const ok = await verifyOtp((user._id as Types.ObjectId).toString(), OtpType.SIGNUP, otp);
    if (!ok) {
      return res.status(400).json({ success: false, message: 'Invalid or expired OTP' });
    }
    user.isVerified = true;
    await user.save();
    const token = generateToken(user);
    const userResponse: UserResponse = user.toObject();
    delete (userResponse as any).password;
    const html = await renderTemplate('welcome', { name: user.name });
    try {
      await sendEmail({ to: email, subject: 'Welcome to ScienceBridge! The starting point for life sciences', html });
    } catch (e) {
      console.error('sendEmail failed:', e);
    }
    return res.json({
      success: true,
      message: 'Email Verified-Your account has been successfully verified.',
      data: { user: userResponse, token }
    });
  } catch (error: any) {
    res.status(500).json({
      success: false,
      message: error.message || 'An error occurred during OTP verification'
    });
  }
};

export const verifyOtpAndRegisterWithLink = async (req: Request, res: Response) => {
  try {
    const { email, otp } = req.params;
    if (!email || !otp) {
      return res.status(400).json({ success: false, message: 'Email and OTP are required' });
    }
    const user = await User.findOne({ email });
    if (!user) {
      return res.status(400).json({ success: false, message: 'user donot exist' });
    }
    if (user.isVerified) {
      return res.status(200).json({ success: true, message: 'Account already verified' });
    }
    const ok = await verifyOtp((user._id as Types.ObjectId).toString(), OtpType.SIGNUP, otp);
    if (!ok) {
      return res.status(400).json({ success: false, message: 'Invalid or expired OTP' });
    }
    user.isVerified = true;
    await user.save();
    const token = generateToken(user);
    const userResponse: UserResponse = user.toObject();
    delete (userResponse as any).password;
    const html = await renderTemplate('welcome', { name: user.name });
    try {
      await sendEmail({ to: email, subject: 'Welcome to ScienceBridge! The starting point for life sciences', html });
    } catch (e) {
      console.error('sendEmail failed:', e);
    }
    const redirectUrl = `${process.env.APP_URL}/preference?email=${user.email}&confirm=true`
    return res.redirect(redirectUrl);
  } catch (error: any) {
    res.status(500).json({
      success: false,
      message: error.message || 'An error occurred during OTP verification'
    });
  }
};

export const resendOtp = async (req: Request, res: Response) => {
  try {
    const { email } = req.body;
    if (!email) return res.status(400).json({ success: false, message: 'Email is required' });
    const user = await User.findOne({ email });
    if (!user || user.isVerified) {
      return res.json({ success: true, message: 'If the account exists, a new OTP has been sent.' });
    }
    const otp = await generateOtp((user._id as Types.ObjectId).toString(), OtpType.SIGNUP);
    const html = await renderTemplate('resend-otp', { name: user.name, otp});
    try {
      await sendEmail({ to: email, subject: 'ScienceBridge Resend OTP Request', html });
    } catch (e) {
      console.error('sendEmail failed:', e);
    }
    return res.json({ success: true, message: 'If the account exists, a new OTP has been sent.' });    
  } catch (error: any) {
    res.status(500).json({
      success: false,
      message: error.message || 'An error occurred while resending OTP'
    });
  }
};

export const forgetPassword = async (req: any, res: Response) => {
  try {
    const { email } = req.body;
    if(!email){
      return res.status(400).json({success: false, message: 'email is required.'})
    }
    const user = await User.findOne({email});
    if(!user){
      return res.status(400).json({success: false, message: 'cannot find user, signup first'})
    }
    const otp = await generateOtp((user._id as Types.ObjectId).toString(), OtpType.FORGOT_PASSWORD);
    const url = `${process.env.APP_URL}/new-password?email=${user.email}&otp=${otp}`
    const html = await renderTemplate("forget-password", { name: user.name, otp,resetLink:url  });
    try {
      await sendEmail({ to: email, subject: 'ScienceBridge password reset code', html });
    } catch (e) {
      console.error('sendEmail failed:', e);
    }
    return res.json({ success: true, message: 'If the account exists, a new OTP has been sent.' });
  } catch (error: any) {
    res.status(500).json({
      success: false,
      message: error.message || 'An error occurred while changing password'
    });
  }
};

export const getallUsers = async (req: any, res: Response) => {
  try {
    const search = req.query.q || "";

    // Case-insensitive regex search in name OR email
    const query: any = {};
    if (search) {
      query.$or = [
        { name: { $regex: search, $options: "i" } },
        { email: { $regex: search, $options: "i" } }
      ];
    }

    const users = await User.find(query).select("name email avatar role headline");

    res.status(200).json({
      success: true,
      message: "",
      users,
    });
  } catch (error: any) {
    res.status(500).json({
      success: false,
      error: error.message || "An error occurred while fetching users",
    });
  }
};

export const getUsersStats = async (req: Request, res: Response) => {
  try {
    // Get date for the last 15 days
    const fifteenDaysAgo = new Date();
    fifteenDaysAgo.setDate(fifteenDaysAgo.getDate() - 15);

    const stats = await User.aggregate([
      {
        $facet: {
          totalUsers: [
            { $count: "count" }
          ],

          activeUsers: [
            {
              $match: {
                isDeleted: false,
                isDisabled: false,
                isVerified: true
              }
            },
            { $count: "count" }
          ],

          inactiveUsers: [
            {
              $match: {
                $or: [
                  { isDeleted: true },
                  { isDisabled: true },
                  { isVerified: false }
                ]
              }
            },
            { $count: "count" }
          ],

          newUsers: [
            {
              $match: {
                createdAt: { $gte: fifteenDaysAgo }
              }
            },
            { $count: "count" }
          ]
        }
      }
    ]);

    const extractCount = (arr: any[]) => arr?.[0]?.count || 0;

    res.status(200).json({
      success: true,
      message: "",
      totalUsers: extractCount(stats[0].totalUsers),
      activeUsers: extractCount(stats[0].activeUsers),
      inactiveUsers: extractCount(stats[0].inactiveUsers),
      newUsers: extractCount(stats[0].newUsers),
    });

  } catch (error: any) {
    res.status(500).json({
      success: false,
      error: error.message || "Failed to fetch user statistics",
    });
  }
};




export const verifyForgotOtpAndResetPassword = async (req: Request, res: Response) => {
  try {
    const { email, otp, newPassword } = req.body;

    if (!email || !otp || !newPassword) {
      return res.status(400).json({
        success: false,
        message: "Email, OTP and newPassword are required"
      });
    }

    const user = await User.findOne({ email });
    if (!user) {
      return res.status(400).json({ success: false, message: "Invalid or expired OTP" });
    }

    // if (!user.isVerified) {
    //   return res.status(403).json({
    //     success: false,
    //     message: "Please verify your email before resetting password"
    //   });
    // }
    const ok = await verifyOtp(
      (user._id as Types.ObjectId).toString(),
      OtpType.FORGOT_PASSWORD,
      otp
    );

    if (!ok) {
      return res.status(400).json({ success: false, message: "Invalid or expired OTP" });
    }
    user.password = newPassword;
    await user.save();
    const token = generateToken(user);
    return res.json({
      success: true,
      message: "Password Reset-Your password has been successfully reset.",
      data: { token }
    });
  } catch (error: any) {
    console.error("verifyForgotOtpAndResetPassword error:", error);
    return res.status(500).json({
      success: false,
      message: error.message || "An error occurred during password reset"
    });
  }
};

// ---- Additional Emails Management ----
export const addAdditionalEmail = async (req: any, res: Response) => {
  try {
    const userId = req.user?.userId;
    const { email, otp } = req.body;
    if (!email) return res.status(400).json({ success: false, message: 'email is required' });
    const emailTrim = String(email).trim().toLowerCase();
    const emailRegex = /^\w+([.-]?\w+)*@\w+([.-]?\w+)*(\.\w{2,3})+$/;
    if (!emailRegex.test(emailTrim)) {
      return res.status(400).json({ success: false, message: 'Invalid email format' });
    }
    const user = await User.findById(userId).select('+password');
    if (!user) return res.status(404).json({ success: false, message: 'User not found' });
    if (user.email === emailTrim) {
      return res.status(400).json({ success: false, message: 'Primary email cannot be added as additional' });
    }
    if (!otp) {
      return res.status(400).json({ success: false, message: 'otp is required' });
    }
    const valid = await verifyOtp(userId, OtpType.ADDITIONAL_EMAIL, otp, emailTrim);
    if (!valid) {
      return res.status(400).json({ success: false, message: 'Invalid or expired OTP for this email' });
    }
    if (!Array.isArray((user as any).additionalEmails)) {
      (user as any).additionalEmails = [];
    }
    if ((user as any).additionalEmails.includes(emailTrim)) {
      return res.status(400).json({ success: false, message: 'Email already added' });
    }
    (user as any).additionalEmails.push(emailTrim);
    await user.save();
    return res.json({ success: true, message: 'Additional email added', data: { additionalEmails: (user as any).additionalEmails } });
  } catch (error: any) {
    return res.status(500).json({ success: false, message: error.message || 'Failed to add additional email' });
  }
};

export const removeAdditionalEmail = async (req: any, res: Response) => {
  try {
    const userId = req.user?.userId;
    const { email } = req.body;
    if (!email) return res.status(400).json({ success: false, message: 'email is required' });
    const emailTrim = String(email).trim().toLowerCase();
    const user = await User.findById(userId);
    if (!user) return res.status(404).json({ success: false, message: 'User not found' });
    if (!Array.isArray((user as any).additionalEmails)) {
      return res.status(400).json({ success: false, message: 'No additional emails set' });
    }
    const before = (user as any).additionalEmails.length;
    (user as any).additionalEmails = (user as any).additionalEmails.filter((e: string) => e !== emailTrim);
    if ((user as any).additionalEmails.length === before) {
      return res.status(404).json({ success: false, message: 'Email not found in additionalEmails' });
    }
    await user.save();
    return res.json({ success: true, message: 'Additional email removed', data: { additionalEmails: (user as any).additionalEmails } });
  } catch (error: any) {
    return res.status(500).json({ success: false, message: error.message || 'Failed to remove additional email' });
  }
};

export const requestAdditionalEmailOtp = async (req: any, res: Response) => {
  try {
    const userId = req.user?.userId;
    const { email } = req.body || {};
    if (!email) return res.status(400).json({ success: false, message: 'email is required' });
    const user = await User.findById(userId);
    if (!user) return res.status(404).json({ success: false, message: 'User not found' });
    const normalized = String(email).trim().toLowerCase();
    if (normalized === user.email) {
      return res.status(400).json({ success: false, message: 'Primary email does not need OTP for addition' });
    }
    if (Array.isArray((user as any).additionalEmails) && (user as any).additionalEmails.includes(normalized)) {
      return res.status(400).json({ success: false, message: 'Email already added' });
    }
    const existingHolder = await User.findOne({ $or: [ { email: normalized }, { additionalEmails: normalized } ] }).select('_id email');
    if (existingHolder) {
      return res.status(400).json({ success: false, message: 'Email already in use by another account' });
    }
    const otp = await generateOtp(userId, OtpType.ADDITIONAL_EMAIL, 6, normalized);
    console.log(otp);
    // try {
    //   await sendEmail({ to: normalized, subject: 'ScienceBridge email confirmation code', html: `<p>Your code: <b>${otp}</b></p>` });
    // } catch (e) {
    //   console.error('sendEmail failed (additional email):', e);
    // }
    return res.json({ success: true, message: 'OTP sent to additional email address (if valid).' });
  } catch (error: any) {
    return res.status(500).json({ success: false, message: error.message || 'Failed to request OTP' });
  }
};

// OAuth Exchange Endpoint - for NextAuth integration
export const oauthExchange = async (req: Request, res: Response) => {
  try {
    // Verify internal secret
    const internalSecret = req.headers['x-internal-secret'];
    if (!process.env.INTERNAL_EXCHANGE_SECRET) {
      return res.status(500).json({ 
        success: false, 
        error: 'Internal exchange secret not configured' 
      });
    }

    if (internalSecret !== process.env.INTERNAL_EXCHANGE_SECRET) {
      return res.status(401).json({ 
        success: false, 
        error: 'Unauthorized - Invalid internal secret' 
      });
    }

    const { email, name, provider, providerAccountId, image } = req.body;

    if (!email) {
      return res.status(400).json({ 
        success: false, 
        error: 'Email is required' 
      });
    }

    // Find or create user by email
    let user = await User.findOne({ email });

    if (!user) {
      // New OAuth user - create without password
      user = new User({
        email,
        name: name || email.split('@')[0],
        password: undefined, // No password for OAuth users
        role: UserRole.RESEARCHER, // Default role for OAuth users
        location: 'Not specified', // Default location
        isVerified: true, // OAuth emails are pre-verified
        avatar: image || undefined,
        providers: provider && providerAccountId ? [{
          provider,
          providerAccountId
        }] : []
      });
      
      await user.save();
    } else {
      // Existing user - link provider if not already linked
      if (provider && providerAccountId) {
        if (!user.providers) {
          user.providers = [];
        }
        
        const providerExists = user.providers.some(
          (p: any) => p.provider === provider && p.providerAccountId === providerAccountId
        );

        if (!providerExists) {
          user.providers.push({ provider, providerAccountId });
          
          // Update name and avatar if OAuth provides better data
          if (name && !user.name) user.name = name;
          if (image && !user.avatar) user.avatar = image;
          
          await user.save();
        }
      }
    }

    // Generate JWT token - same as regular login
    const token = generateToken(user);

    const userResponse: UserResponse = user.toObject();
    delete userResponse.password;

    res.json({
      success: true,
      message: 'OAuth exchange successful',
      data: {
        token,
        user: {
          id: (user._id as Types.ObjectId).toString(),
          email: user.email,
          name: user.name,
          role: user.role,
          avatar: user.avatar
        }
      }
    });
  } catch (error: any) {
    console.error('OAuth exchange error:', error);
    res.status(500).json({
      success: false,
      error: error.message || 'An error occurred during OAuth exchange'
    });
  }
};