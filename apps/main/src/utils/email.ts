// src/utils/email.ts
import sgMail from '@sendgrid/mail';

sgMail.setApiKey(process.env.SENDGRID_API_KEY as string);

export interface SendEmailOptions {
  to: string;
  subject: string;
  html: string;
  from?: string; // optional, defaults to env var
}

/**
 * Sends an email using SendGrid
 */
export async function sendEmail({
  to,
  subject,
  html,
  from = process.env.SENDGRID_FROM as string,
}: SendEmailOptions): Promise<void> {
  const msg = {
    to,
    from,
    subject,
    html,
  };

  try {
    await sgMail.send(msg);
    console.log(`Email sent to ${to}`);
  } catch (error: any) {
    console.error(`❌ Failed to send email to ${to}`, error.response?.body || error.message);
    throw new Error('Email sending failed');
  }
}
