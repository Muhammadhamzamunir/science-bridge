import { Router } from 'express';
import { signup, login, changePassword, getMe, verifyOtpAndRegister, resendOtp,getallUsers, verifyForgotOtpAndResetPassword, forgetPassword,addPreferences, verifyUserOtp, verifyOtpAndRegisterWithLink, addAdditionalEmail, removeAdditionalEmail, requestAdditionalEmailOtp, oauthExchange, getUsersStats } from '../controllers/authController';
import { requireAdditionalEmailOtp } from '../middleware/additionalEmailOtp';
import { validateSignup } from '../middleware/signupValidator';
import { validateLogin } from '../middleware/loginValidator';
import { authenticateToken } from '../middleware/auth';
import { validateChangePassword } from '../middleware/changePasswordValidator';
import { validateOtpVerification, validateResendOtp } from '../middleware/otpValidator';
const router = Router();

// Public routes
router.post('/signup', validateSignup, signup);
router.post('/verify-otp', verifyUserOtp);
router.post('/verify-otp-register', validateOtpVerification, verifyOtpAndRegister);
router.get('/verify-otp-register-link/:email/:otp', verifyOtpAndRegisterWithLink);
router.post('/resend-otp', validateResendOtp, resendOtp);
router.post('/login', validateLogin, login);

// OAuth exchange endpoint (for NextAuth)
router.post('/exchange', oauthExchange);

router.post('/forget-password', forgetPassword);
router.post('/verify-otp-forget-password', verifyForgotOtpAndResetPassword);

router.post('/preferences', addPreferences);
router.use(authenticateToken)
router.post('/change-password', validateChangePassword, changePassword);
router.get('/me', getMe);
router.get('/users/all', getallUsers);
router.get('/users/analytics', getUsersStats);

// adding additional emails
router.post('/additional-email/request-otp', requestAdditionalEmailOtp);
router.post('/additional-email', requireAdditionalEmailOtp, addAdditionalEmail);
router.post('/additional-email/remove', removeAdditionalEmail);


export default router; 