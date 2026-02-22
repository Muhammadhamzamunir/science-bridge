import { Request, Response } from 'express';
import { sendEmail } from '../utils/email';
import { renderTemplate } from '../utils/template';
export const contactUs = async (req: Request, res: Response) => {
    const { name, email, title, company, phone, subject, message } = req.body;
    if (!name || !email || !phone || !message) {
      return res.status(400).json({
        success: false,
        message: 'Missing Fields-Name, email, phone, and message are required.',
      });
    }
  
    try {
      const emailHtml = await renderTemplate('contact-form', {
        name,
        email,
        title,
        phone,
        message,
        company,
        subject
      });

      await sendEmail({
        to: email,
        subject: 'ScienceBridge Contact Form Submission',
        html: emailHtml,
      });
  
      res.status(200).json({
        success: true,
        message: 'Message Sent-Your contact form has been submitted successfully.',
      });
    } catch (error) {
      res.status(500).json({
        success: false,
        message: 'Submission Failed-Unable to process your request, please try again later.',
        error: error instanceof Error ? error.message : 'Unknown error',
      });
    }
  };
  