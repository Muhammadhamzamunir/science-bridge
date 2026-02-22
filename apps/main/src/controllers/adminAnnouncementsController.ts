import { Request, Response } from "express";
import { AdminAnnouncement } from "../models/adminAnnouncement";
import { User } from "../models/userModel";
import { sendEmail } from "../utils/email";
import { renderTemplate } from "../utils/template";
import { S3Service } from "../utils/s3";

export const createAdminAnnouncement = async (req: Request, res: Response) => {
    try {
        let { type, recipients, subject, messageBody } = req.body;
        if (!type || !recipients || !subject || !messageBody) {
            return res.status(400).json({ 
                success: false, 
                message: "Missing required fields-type, recipients, subject, and messageBody are required" 
            });
        }
        if (typeof recipients === 'string') {
            try {
                recipients = JSON.parse(recipients);
            } catch (e) {
                recipients = [recipients];
            }
        }

        if (!Array.isArray(recipients)) {
            return res.status(400).json({ 
                success: false, 
                message: "Recipients must be an array" 
            });
        }
        recipients = recipients.map((r: string) => r.toLowerCase().trim());

        let attachmentUrls: string[] = [];
        if (req.files && Array.isArray(req.files)) {
  // Upload all files to S3
  const uploadPromises = req.files.map((file: Express.Multer.File) =>
    S3Service.uploadFile(file, 'public', 'admin-announcements')
  );

  const results = await Promise.all(uploadPromises);

  // Extract secure S3 URLs
  attachmentUrls = results.map((res) => res.url);
}

        const announcement = new AdminAnnouncement({
            type,
            recipients,
            subject,
            messageBody,
            attachments: attachmentUrls,
        });

        await announcement.save();

        // Send emails if type is "email"
        if (type === "email") {
            try {
                // Determine which users to email
                let usersToEmail;
                
                // Check if "all users" is in recipients (already normalized to lowercase)
                const hasAllUsers = recipients.includes("all-users");

                if (hasAllUsers) {
                    // Get all users
                    usersToEmail = await User.find({ 
                        isDeleted: { $ne: true },
                        isDisabled: { $ne: true }
                    }).select('email name').lean();
                } else {
                    // Get users with specific roles
                    usersToEmail = await User.find({ 
                        role: { $in: recipients },
                        isDeleted: { $ne: true },
                        isDisabled: { $ne: true }
                    }).select('email name').lean();
                }

                // Render email template
                const emailHtml = await renderTemplate('admin-announcement', {
                    subject,
                    messageBody,
                    attachments: attachmentUrls
                });

                // Send email to each user
                const emailPromises = usersToEmail.map((user) =>
                    sendEmail({
                        to: user.email,
                        subject: subject,
                        html: emailHtml
                    }).catch(error => {
                        console.error(`Failed to send email to ${user.email}:`, error);
                        // Don't throw, continue with other emails
                    })
                );

                await Promise.allSettled(emailPromises);
                
                console.log(`✅ Emails sent to ${usersToEmail.length} users`);
            } catch (emailError) {
                console.error("Error sending emails:", emailError);
                // Don't fail the request if emails fail
                // Announcement is already saved
            }
        }

        return res.status(201).json({ 
            success: true, 
            message: type === "email" 
                ? "Announcement created and emails sent"
                : "Announcement created-requested by admin",
            data: announcement 
        });

    } catch (error: any) {
        console.error("Error creating admin announcement:", error);
        return res.status(500).json({ 
            success: false, 
            message: "Failed-Unable to create announcement",
            error: error.message 
        });
    }
}
export const getAdminAnnouncements = async (req: Request, res: Response) => {
    try {
        const page = Math.max(parseInt(String(req.query.page ?? 1), 10) || 1, 1);
        const limit = Math.max(parseInt(String(req.query.limit ?? 10), 10) || 10, 1);
        const skip = (page - 1) * limit;
        const [announcements, total] = await Promise.all([
            AdminAnnouncement.find()
                .sort({ createdAt: -1 })
                .skip(skip)
                .limit(limit)
                .lean(),
            AdminAnnouncement.countDocuments()
        ]);
        const hasMore = skip + announcements.length < total;
        const totalPages = Math.ceil(total / limit);

        return res.status(200).json({ 
            success: true, 
            message: "",
            data: {
                announcements,
                pagination: {
                    page,
                    limit,
                    total,
                    totalPages,
                    hasMore,
                    loaded: skip + announcements.length
                }
            }
        });
    } catch (error: any) {
        console.error("Error getting admin announcements:", error);
        return res.status(500).json({ 
            success: false, 
            message: "Failed-Unable to get announcements",
            error: error.message 
        });
    }
}
export const getAdminAnnouncementById = async (req: Request, res: Response) => {
    try {
        const announcement = await AdminAnnouncement.findById(req.params.id);
        return res.status(200).json({ success: true, data: announcement });
    } catch (error: any) {
        return res.status(500).json({ 
            success: false, 
            message: "Failed-Unable to get announcement by id",
            error: error.message 
        });
    }
}