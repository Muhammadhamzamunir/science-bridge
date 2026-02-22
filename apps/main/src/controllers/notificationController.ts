// controllers/notificationController.ts
import { Request, Response } from "express";
import { Notification } from "../models/notification";
import { User } from "../models/userModel";
import { Types } from "mongoose";


export const getNotifications = async (req: any, res: Response) => {
  try {
    const userId = req.user?.userId;
    const me = await User.findById(userId).select('blocks');
    const scopedBlocks = new Map<string, Set<string>>(
      ((me as any)?.blocks ?? [])
        .filter((b: any) => b?.user?.toString?.())
        .map((b: any) => [
          b.user.toString(),
          new Set<string>((b?.scopes ?? []).map((s: any) => String(s)))
        ])
    );

    const notifications = await Notification.find({
      $or: [
        { userId },            
        { isSystem: true },
      ],
    })
      .sort({ createdAt: -1 })
      .populate('sender','name email avatar headline');
    const filtered = notifications.filter((n: any) => {
      const senderId = n?.sender?._id?.toString?.();
      if (!senderId) return true;
      if (n.isSystem) return true;
      const scopes = scopedBlocks.get(senderId);
      if (!scopes) return true;
      return !(scopes.has('everything') || scopes.has('notifications'));
    });

    res.json({success:true, message:'',notifications: filtered});
  } catch (error) {
    res.status(500).json({ error: "Failed to fetch notifications" });
  }
};


export const markAsRead = async (req: any, res: Response) => {
  try {
    const { id } = req.params;
    const notification = await Notification.findByIdAndUpdate(
      id,
      { read: true },
      { new: true }
    );
    res.json({success:true, message:'',notification});
  } catch (error) {
    res.status(500).json({ error: "Failed to mark notification as read" });
  }
};


export const markAllAsRead = async (req: any, res: Response) => {
  try {
    const userId  = req.user.userId;
    await Notification.updateMany(
      { $or: [{ userId }, { isSystem: true }], read: false },
      { read: true }
    );
    res.json({ success: true, message:'' });
  } catch (error) {
    res.status(500).json({ error: "Failed to mark all as read" });
  }
};


export const blockUserNotifications = async (req: any, res: Response) => {
  try {
    const requesterId = req.user?.userId;
    const { blockedUserId } = req.params as { blockedUserId: string };
    const { scope } = (req.body || {}) as { scope?: string };

    if (!Types.ObjectId.isValid(blockedUserId)) {
      return res.status(400).json({ success: false, message: 'Invalid blockedUserId' });
    }
    if (requesterId === blockedUserId) {
      return res.status(400).json({ success: false, message: 'Cannot block yourself' });
    }

    const blockScope = scope && typeof scope === 'string' ? scope : 'notifications';
    
    // Check if user is already blocked and add scope if needed
    const me = await User.findById(requesterId).select('blocks');
    const existingBlock = ((me as any)?.blocks ?? []).find((b: any) => b.user.toString() === blockedUserId);
    
    let updated;
    if (existingBlock) {
      // User already blocked, add scope if not present
      const currentScopes = existingBlock.scopes ?? [];
      if (!currentScopes.includes(blockScope)) {
        updated = await User.findByIdAndUpdate(
          requesterId,
          { $pull: { blocks: { user: new Types.ObjectId(blockedUserId) } } },
          { new: true }
        );
        updated = await User.findByIdAndUpdate(
          requesterId,
          { $addToSet: { blocks: { user: new Types.ObjectId(blockedUserId), scopes: [...currentScopes, blockScope] } } },
          { new: true }
        );
      } else {
        updated = me;
      }
    } else {
      // New block
      updated = await User.findByIdAndUpdate(
        requesterId,
        { $addToSet: { blocks: { user: new Types.ObjectId(blockedUserId), scopes: [blockScope] } } },
        { new: true }
      );
    }

    return res.json({ success: true, message: 'User notifications blocked', blocks: updated?.blocks ?? [] });
  } catch (error) {
    return res.status(500).json({ success: false, message: 'Failed to block user' });
  }
};


export const unblockUserNotifications = async (req: any, res: Response) => {
  try {
    const requesterId = req.user?.userId;
    const { blockedUserId } = req.params as { blockedUserId: string };

    if (!Types.ObjectId.isValid(blockedUserId)) {
      return res.status(400).json({ success: false, message: 'Invalid blockedUserId' });
    }
      const updated = await User.findByIdAndUpdate(
        requesterId,
        { $pull: { blocks: { user: new Types.ObjectId(blockedUserId) } } },
        { new: true }
      ).select('blocks');
      return res.json({ success: true, message: 'User notifications unblocked', blocks: updated?.blocks ?? [] });
  } catch (error) {
    return res.status(500).json({ success: false, message: 'Failed to unblock user' });
  }
};


// export const notifyFollowersOnNewOpportunity = async (req: Request, res: Response) => {
//   try {
//     const { opportunityId } = req.params;
//     if (!opportunityId) {
//       return res.status(400).json({ success: false, message: "opportunityId is required" });
//     }

//     const opportunity = await Opportunity.findById(opportunityId)
//       .select("_id title user");

//     if (!opportunity) {
//       return res.status(404).json({ success: false, message: "Opportunity not found" });
//     }

//     const authorId = (opportunity.user as Types.ObjectId).toString();
//     const already = await Notification.exists({
//       sender: authorId,
//       "metadata.type": "opportunity:new",
//       "metadata.opportunityId": (opportunity._id as Types.ObjectId).toString(),
//     });

//     if (already) {
//       return res.status(409).json({
//         success: false,
//         message: "Notification for this opportunity has already been sent.",
//       });
//     }
//     const networkDoc = await Network.findOne({ author: authorId })
//       .select("followers.userId");

//     const followerIds: string[] = (networkDoc?.followers ?? [])
//       .map(f => f.userId?.toString())
//       .filter(Boolean) as string[];

//     const recipientIds = followerIds.filter(id => id !== authorId);

//     if (recipientIds.length === 0) {
//       return res.json({
//         success: true,
//         message: "No followers to notify.",
//         notifiedCount: 0,
//       });
//     }
//     const message = "posted a new opportunity";
//     const notification = await createBatchNotification(message, {
//       userId: recipientIds,             
//       sender: authorId,                
//       isSystem: false,
//       metadata: {
//         type: "opportunity:new",
//         opportunityId: (opportunity._id as Types.ObjectId).toString(),
//         opportunityTitle: opportunity.title,
//         authorId,
//       },
//     });

//     return res.json({
//       success: true,
//       message: "Notification created.",
//       notifiedCount: recipientIds.length,
//       notificationId: notification._id,
//     });
//   } catch (error) {
//     console.error("notifyFollowersOnNewOpportunity error:", error);
//     return res.status(500).json({
//       success: false,
//       message: "Failed to create notifications",
//     });
//   }
// };

// export const notifyOnEquitableResource = async (req: Request, res: Response) => {
//   try {
//     const {
//       equitableId,
//       equitableFolderId,
//       globalFileId,                          
//     } = req.body as {
//       equitableId?: string;
//       equitableFolderId?: string;
//       globalFileId?: string;                 
//     };

//     const provided = [
//       ["equitableId", equitableId],
//       ["equitableFolderId", equitableFolderId],
//       ["globalFileId", globalFileId],        
//     ].filter(([, v]) => !!v);

//     if (provided.length !== 1) {
//       return res.status(400).json({
//         success: false,
//         message:
//           "Exactly one of {equitableId, equitableFolderId, globalFileId} must be provided.",
//       });
//     }

//     const [kind, rawId] = provided[0] as
//       | ["equitableId", string]
//       | ["equitableFolderId", string]
//       | ["globalFileId", string];            

//     if (!Types.ObjectId.isValid(rawId)) {
//       return res.status(400).json({ success: false, message: `Invalid ${kind}` });
//     }

//     let recipients: string[] = [];
//     let senderId = "";
//     let message = "";
//     let metadata: Record<string, any> = {};
//     let contextName = "";

//     if (kind === "equitableId") {
//       const equitable = await Equitable.findById(rawId)
//         .select("_id name label uploadedBy sharedWith version isLatest originalFile");

//       if (!equitable) {
//         return res.status(404).json({ success: false, message: "Equitable not found" });
//       }

//       senderId = equitable.uploadedBy.toString();
//       const sharees = (equitable.sharedWith ?? []).map((id: any) => id?.toString()).filter(Boolean) as string[];

//       // Dedup against prior notifs for this equitable
//       const prior = await Notification.find({
//         sender: senderId,
//         "metadata.equitableId": (equitable._id as Types.ObjectId).toString(),
//         "metadata.type": { $in: ["equitable:new", "equitable:version", "equitable:share"] },
//       }).select("userId");

//       const already = new Set<string>();
//       for (const n of prior) for (const uid of (n.userId ?? [])) already.add(String(uid));

//       const recipientSet = new Set<string>(sharees);
//       recipientSet.delete(senderId);
//       for (const uid of Array.from(recipientSet)) if (already.has(uid)) recipientSet.delete(uid);
//       recipients = Array.from(recipientSet);

//       const isNewVersion = Boolean(equitable.originalFile) && (equitable as any).version > 1;
//       message = isNewVersion ? "shared a new version of an equitable with you" : "shared a new equitable with you";
//       metadata = {
//         type: isNewVersion ? "equitable:version" : "equitable:new",
//         equitableId: (equitable._id as Types.ObjectId).toString(),
//         name: equitable.name,
//         label: equitable.label,
//         version: (equitable as any).version,
//         originalFileId: (equitable as any).originalFile?.toString?.(),
//       };
//       contextName = equitable.name;
//     }

//     // --- Case 2: EquitableFolder (folder share) ---
//     if (kind === "equitableFolderId") {
//       const folder = await EquitableFolder.findById(rawId)
//         .select("_id name createdBy sharedWith parentFolder");

//       if (!folder) {
//         return res.status(404).json({ success: false, message: "EquitableFolder not found" });
//       }

//       senderId = folder.createdBy.toString();
//       const sharees = (folder.sharedWith ?? []).map((id: any) => id?.toString()).filter(Boolean) as string[];

//       // Dedup against prior folder notifs
//       const prior = await Notification.find({
//         sender: senderId,
//         "metadata.equitableFolderId": (folder._id as Types.ObjectId).toString(),
//         "metadata.type": { $in: ["equitableFolder:new", "equitableFolder:share"] },
//       }).select("userId");

//       const already = new Set<string>();
//       for (const n of prior) for (const uid of (n.userId ?? [])) already.add(String(uid));

//       const recipientSet = new Set<string>(sharees);
//       recipientSet.delete(senderId);
//       for (const uid of Array.from(recipientSet)) if (already.has(uid)) recipientSet.delete(uid);
//       recipients = Array.from(recipientSet);

//       message = "shared an equitable folder with you";
//       metadata = {
//         type: "equitableFolder:share",
//         equitableFolderId: (folder._id as Types.ObjectId).toString(),
//         name: folder.name,
//         parentFolderId: (folder as any).parentFolder?.toString?.(),
//       };
//       contextName = folder.name;
//     }

//     // --- Case 3: EquitableFileVersion (new version row) ---
//     // if (kind === "equitableFileVersionId") {
//     //   const version = await EquitableFileVersion.findById(rawId)
//     //     .select("_id parentFile uploadedBy createdAt");

//     //   if (!version) {
//     //     return res.status(404).json({ success: false, message: "EquitableFileVersion not found" });
//     //   }

//     //   const parent = await Equitable.findById(version.parentFile)
//     //     .select("_id name label sharedWith");

//     //   if (!parent) {
//     //     return res.status(404).json({ success: false, message: "Parent Equitable not found" });
//     //   }

//     //   senderId = version.uploadedBy.toString();
//     //   const sharees = (parent.sharedWith ?? []).map((id: any) => id?.toString()).filter(Boolean) as string[];

//     //   // Dedup against prior parent-file notifs
//     //   const prior = await Notification.find({
//     //     sender: senderId,
//     //     $or: [
//     //       { "metadata.equitableId": (parent._id as Types.ObjectId).toString() },
//     //       { "metadata.equitableFileVersionId": (version._id as Types.ObjectId).toString() },
//     //     ],
//     //     "metadata.type": { $in: ["equitable:new", "equitable:version", "equitable:share", "equitableFileVersion:new"] },
//     //   }).select("userId");

//     //   const already = new Set<string>();
//     //   for (const n of prior) for (const uid of (n.userId ?? [])) already.add(String(uid));

//     //   const recipientSet = new Set<string>(sharees);
//     //   recipientSet.delete(senderId);
//     //   for (const uid of Array.from(recipientSet)) if (already.has(uid)) recipientSet.delete(uid);
//     //   recipients = Array.from(recipientSet);

//     //   message = "shared a new version of an equitable with you";
//     //   metadata = {
//     //     type: "equitableFileVersion:new",
//     //     equitableFileVersionId: (version._id as Types.ObjectId).toString(),
//     //     equitableId: (parent._id as Types.ObjectId).toString(),
//     //     name: parent.name,
//     //     label: parent.label,
//     //     createdAt: version.createdAt,
//     //   };
//     //   contextName = parent.name;
//     // }

//     // --- Case 4: GlobalFile (type === 'equitable') ---
//     if (kind === "globalFileId") {
//       const gf = await GlobalFile.findById(rawId)
//         .select("_id name label uploadedBy sharedWith type");

//       if (!gf) {
//         return res.status(404).json({ success: false, message: "GlobalFile not found" });
//       }

//       if (gf.type !== "equitable") {
//         // Silently no-op: not the kind we notify for
//         return res.json({
//           success: true,
//           message: `GlobalFile type '${gf.type}' is not 'equitable'. No notifications sent.`,
//           notifiedCount: 0,
//         });
//       }

//       senderId = gf.uploadedBy.toString();
//       const sharees = (gf.sharedWith ?? []).map((id: any) => id?.toString()).filter(Boolean) as string[];

//       // Dedup against prior notifs for this global file
//       const prior = await Notification.find({
//         sender: senderId,
//         "metadata.globalFileId": (gf._id as Types.ObjectId).toString(),
//         "metadata.type": { $in: ["globalFile:equitable:new", "globalFile:equitable:share"] },
//       }).select("userId");

//       const already = new Set<string>();
//       for (const n of prior) for (const uid of (n.userId ?? [])) already.add(String(uid));

//       const recipientSet = new Set<string>(sharees);
//       recipientSet.delete(senderId);
//       for (const uid of Array.from(recipientSet)) if (already.has(uid)) recipientSet.delete(uid);
//       recipients = Array.from(recipientSet);

//       message = "shared a global equitable file with you";
//       metadata = {
//         type: "globalFile:equitable:new",
//         globalFileId: (gf._id as Types.ObjectId).toString(),
//         name: gf.name,
//         label: gf.label,
//       };
//       contextName = gf.name;
//     }

//     if (!recipients.length) {
//       return res.json({
//         success: true,
//         message: "No new recipients to notify.",
//         notifiedCount: 0,
//       });
//     }

//     const notification = await createBatchNotification(message, {
//       userId: recipients,
//       sender: senderId,
//       isSystem: false,
//       metadata,
//     });

//     return res.json({
//       success: true,
//       message: "Notification created.",
//       notifiedCount: recipients.length,
//       notificationId: notification._id,
//       context: { kind, id: rawId, name: contextName },
//     });
//   } catch (error) {
//     console.error("notifyOnEquitableResource error:", error);
//     return res.status(500).json({ success: false, message: "Failed to create notification" });
//   }
// };

// export const notifyOnLicensifyResource = async (req: Request, res: Response) => {
//   try {
//     const {
//       licensifyId,
//       licensifyFolderId,
//       globalFileId,
//     } = req.body as {
//       licensifyId?: string;
//       licensifyFolderId?: string;
//       globalFileId?: string;
//     };

//     // Exactly one must be present
//     const provided = [
//       ["licensifyId", licensifyId],
//       ["licensifyFolderId", licensifyFolderId],
//       ["globalFileId", globalFileId],
//     ].filter(([, v]) => !!v);

//     if (provided.length !== 1) {
//       return res.status(400).json({
//         success: false,
//         message: "Exactly one of {licensifyId, licensifyFolderId, globalFileId} must be provided.",
//       });
//     }

//     const [kind, rawId] = provided[0] as
//       | ["licensifyId", string]
//       | ["licensifyFolderId", string]
//       | ["globalFileId", string];

//     if (!Types.ObjectId.isValid(rawId)) {
//       return res.status(400).json({ success: false, message: `Invalid ${kind}` });
//     }

//     let recipients: string[] = [];
//     let senderId = "";
//     let message = "";
//     let metadata: Record<string, any> = {};
//     let contextName = "";

//     // --- Case 1: Licensify file ---
//     if (kind === "licensifyId") {
//       const lic = await Licensify.findById(rawId)
//         .select("_id name label uploadedBy sharedWith folder version isLatest originalFile");

//       if (!lic) {
//         return res.status(404).json({ success: false, message: "License agreement not found" });
//       }

//       senderId = lic.uploadedBy.toString();
//       const sharees = (lic.sharedWith ?? []).map((id: any) => id?.toString()).filter(Boolean) as string[];

//       // Dedup against prior notifications for this licensify file
//       const prior = await Notification.find({
//         sender: senderId,
//         "metadata.licensifyId": (lic._id as Types.ObjectId).toString(),
//         "metadata.type": { $in: ["licensify:new", "licensify:version", "licensify:share"] },
//       }).select("userId");

//       const already = new Set<string>();
//       for (const n of prior) for (const uid of (n.userId ?? [])) already.add(String(uid));

//       const recipientSet = new Set<string>(sharees);
//       recipientSet.delete(senderId);
//       for (const uid of Array.from(recipientSet)) if (already.has(uid)) recipientSet.delete(uid);
//       recipients = Array.from(recipientSet);

//       const isNewVersion = Boolean(lic.originalFile) && lic.version > 1;
//       message = isNewVersion
//         ? "shared a new version of a license agreement with you"
//         : "shared a new license agreement with you";

//       metadata = {
//         type: isNewVersion ? "licensify:version" : "licensify:new",
//         licensifyId: (lic._id as Types.ObjectId).toString(),
//         name: lic.name,
//         label: lic.label,
//         version: lic.version,
//         folderId: (lic as any).folder?.toString?.(),
//         originalFileId: (lic as any).originalFile?.toString?.(),
//       };
//       contextName = lic.name;
//     }

//     // --- Case 2: LicensifyFolder (folder share) ---
//     if (kind === "licensifyFolderId") {
//       const folder = await LicensifyFolder.findById(rawId)
//         .select("_id name createdBy sharedWith parentFolder");

//       if (!folder) {
//         return res.status(404).json({ success: false, message: "LicensifyFolder not found" });
//       }

//       senderId = folder.createdBy.toString();
//       const sharees = (folder.sharedWith ?? []).map((id: any) => id?.toString()).filter(Boolean) as string[];

//       // Dedup against prior folder notifications
//       const prior = await Notification.find({
//         sender: senderId,
//         "metadata.licensifyFolderId": (folder._id as Types.ObjectId).toString(),
//         "metadata.type": { $in: ["licensifyFolder:new", "licensifyFolder:share"] },
//       }).select("userId");

//       const already = new Set<string>();
//       for (const n of prior) for (const uid of (n.userId ?? [])) already.add(String(uid));

//       const recipientSet = new Set<string>(sharees);
//       recipientSet.delete(senderId);
//       for (const uid of Array.from(recipientSet)) if (already.has(uid)) recipientSet.delete(uid);
//       recipients = Array.from(recipientSet);

//       message = "shared a licensify folder with you";
//       metadata = {
//         type: "licensifyFolder:share",
//         licensifyFolderId: (folder._id as Types.ObjectId).toString(),
//         name: folder.name,
//         parentFolderId: (folder as any).parentFolder?.toString?.(),
//       };
//       contextName = folder.name;
//     }

//     // --- Case 3: GlobalFile (type === 'licensify') ---
//     if (kind === "globalFileId") {
//       const gf = await GlobalFile.findById(rawId)
//         .select("_id name label uploadedBy sharedWith type");

//       if (!gf) {
//         return res.status(404).json({ success: false, message: "GlobalFile not found" });
//       }

//       if (gf.type !== "licensify") {
//         return res.json({
//           success: true,
//           message: `GlobalFile type '${gf.type}' is not 'licensify'. No notifications sent.`,
//           notifiedCount: 0,
//         });
//       }

//       senderId = gf.uploadedBy.toString();
//       const sharees = (gf.sharedWith ?? []).map((id: any) => id?.toString()).filter(Boolean) as string[];

//       // Dedup against prior notifications for this global file (licensify)
//       const prior = await Notification.find({
//         sender: senderId,
//         "metadata.globalFileId": (gf._id as Types.ObjectId).toString(),
//         "metadata.type": { $in: ["globalFile:licensify:new", "globalFile:licensify:share"] },
//       }).select("userId");

//       const already = new Set<string>();
//       for (const n of prior) for (const uid of (n.userId ?? [])) already.add(String(uid));

//       const recipientSet = new Set<string>(sharees);
//       recipientSet.delete(senderId);
//       for (const uid of Array.from(recipientSet)) if (already.has(uid)) recipientSet.delete(uid);
//       recipients = Array.from(recipientSet);

//       message = "shared a new license global agreement with you";
//       metadata = {
//         type: "globalFile:licensify:new",
//         globalFileId: (gf._id as Types.ObjectId).toString(),
//         name: gf.name,
//         label: gf.label,
//       };
//       contextName = gf.name;
//     }

//     if (!recipients.length) {
//       return res.json({
//         success: true,
//         message: "No new recipients to notify.",
//         notifiedCount: 0,
//       });
//     }

//     const notification = await createBatchNotification(message, {
//       userId: recipients,
//       sender: senderId,
//       isSystem: false,
//       metadata,
//     });

//     return res.json({
//       success: true,
//       message: "Notification created.",
//       notifiedCount: recipients.length,
//       notificationId: notification._id,
//       context: { kind, id: rawId, name: contextName },
//     });
//   } catch (error) {
//     console.error("notifyOnLicensifyResource error:", error);
//     return res.status(500).json({ success: false, message: "Failed to create notification" });
//   }
// };

// export const notifyReporterOnReportReceived = async (req: Request, res: Response) => {
//   try {
//     const { reportId } = req.params;

//     if (!reportId) {
//       return res.status(400).json({ success: false, message: "reportId is required" });
//     }
//     if (!Types.ObjectId.isValid(reportId)) {
//       return res.status(400).json({ success: false, message: "Invalid reportId" });
//     }

//     const report = await Report.findById(reportId)
//       .select("_id reporter targetType targetId reason status createdAt");

//     if (!report) {
//       return res.status(404).json({ success: false, message: "Report not found" });
//     }

//     const reporterId = report.reporter.toString();
//     const targetIdStr = report.targetId.toString();
//     const targetType = report.targetType;
//     const reportIdStr = (report._id as Types.ObjectId).toString();

//     const already = await Notification.exists({
//       sender: reporterId,
//       "metadata.reportId": reportIdStr,
//       "metadata.type": "report:received",
//     });

//     if (already) {
//       return res.status(409).json({
//         success: false,
//         message: `this ${targetType} ${targetIdStr} is already reported`,
//       });
//     }

//     const message = `Your report for ${targetType} ${targetIdStr} has been received by our team. We'll get back to you.`;

//     const notification = await createBatchNotification(message, {
//       sender: reporterId,         
//       isSystem: true,
//       metadata: {
//         type: "report:received",
//         reportId: reportIdStr,
//         targetType,
//         targetId: targetIdStr,
//         reason: report.reason,
//         status: report.status, 
//         reportedAt: report.createdAt,
//       },
//     });

//     return res.json({
//       success: true,
//       message: "Report receipt notification created.",
//       notificationId: notification._id,
//       notifiedUserId: reporterId,
//     });
//   } catch (error) {
//     console.error("notifyReporterOnReportReceived error:", error);
//     return res.status(500).json({ success: false, message: "Failed to create notification" });
//   }
// };



