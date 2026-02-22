import { Request, Response, NextFunction } from 'express';
import { UserFeed } from '../models/userFeedModel';
import mongoose, { Types } from 'mongoose';
import { UserRole } from '../utils/enums';
import { Network } from '../models/networkModel';
import { createBatchNotification, createNotification } from '../utils/notification';
import { User } from '../models/userModel';
import { getSocketInstance } from '../socket/socket';
import { Chat, Message } from '../models/Chat';
import { S3Service } from '../utils/s3';

export const createUserFeed = async (req: any, res: Response, next: NextFunction) => {
  try {
    const { title, content, tags, postType, patentNumber, grantNumber } = req.body;

    const userId = req.user?.userId;

    let media = [];
    if (req.file) {
      const result = await S3Service.uploadFile(req.file, 'public', 'feeds');
      media.push({
        url: result.url,
        urlKey: result.key,
        type: 'image',
        alt: title || 'feed-image',
        order: 0
      });
    }

    const parsedTags =  JSON.parse(tags);

    const newFeed = new UserFeed({
      author: userId,
      title,
      content,
      patentNumber,
      grantNumber,
      tags: parsedTags ? (Array.isArray(parsedTags) ? parsedTags : [parsedTags]) : [],
      media,
      postType
    });

    const savedFeed = await newFeed.save();


    //Notification Start
            const authorId = req?.user?.userId;
            const networkDoc = await Network.findOne({ author: authorId })
              .select("followers.userId");
        
            const followerIds: string[] = (networkDoc?.followers ?? [])
              .map(f => f.userId?.toString())
              .filter(Boolean) as string[];
        
            const recipientIds = followerIds.filter(id => id !== authorId);
        
            const message = "add a new post";
             await createBatchNotification(message, {
              userId: recipientIds,             
              sender: req?.user?.userId,                
              isSystem: false,
              metadata: {
                type: "feed:new",
                fundingId: (savedFeed._id as Types.ObjectId).toString(),
                fundingTitle: savedFeed.title,
              },
            });
            //Notification End

    const populatedFeed = await savedFeed
      .populate('author', 'email role avatar');

    res.status(201).json({
      success: true,
      message: 'Post Created-Your post has been created successfully.',
      data: populatedFeed
    });

  } catch (error) {
    console.error('Error creating feed:', error);
    next(error);
  }
};

export const getUserFeeds = async (req: any, res: Response, next: NextFunction) => {
  try {
    const userId = req.user?.userId;
    if (!userId || !Types.ObjectId.isValid(userId)) {
      return res.status(401).json({ success: false, message: "Unauthorized-Please log in to continue." });
    }
    const page = Math.max(parseInt(String(req.query.page ?? 1), 10) || 1, 1);
    const rawLimit = Number(req.query.limit);
    const limit = Number.isFinite(rawLimit)
    ? Math.min(Math.max(rawLimit, 1), 100)
    : 100; 
    const skip = (page - 1) * limit;
    const query: any = { author: userId, isDeleted: { $ne: true } };

    const [feeds, total] = await Promise.all([
      UserFeed.find(query)
        .sort({ createdAt: -1 })
        // .skip(skip)
        // .limit(limit)
        .populate("author", "email role avatar"),
      UserFeed.countDocuments(query),
    ]);

    return res.status(200).json({
      success: true,
      message: '',
      data: {
        feeds, 
        page,
        limit,
        total, 
        totalPages: Math.ceil(total / limit),
        hasNext: skip + feeds.length < total,
        hasPrev: page > 1,
      },
    });
  } catch (error) {
    next(error);
  }
};

export const getUserFeedById = async (req: any, res: Response, next: NextFunction) => {
  try {
    const { id } = req.params;
    if (!id || !Types.ObjectId.isValid(id)) {
      return res.status(400).json({ success: false, message: "Invalid Feed-The feed ID is not valid." });
    }
    const feed = await UserFeed.findOne({ _id: id, isDeleted: { $ne: true } })
      .populate("author", "name role avatar headline");
    if (!feed) {
      return res.status(404).json({ success: false, message: "Post Not Found-The feed doesn't exist." });
    }
    return res.status(200).json({ success: true, message: '', post:feed });
  } catch (error) {
    next(error);
  }
}

export const updateUserFeed = async (req: any, res: Response, next: NextFunction) => {
  try {
    const { id } = req.params;
    const { title, content, tags, media, postType } = req.body;
    const userId = req.user?.userId;
    if (!userId || !Types.ObjectId.isValid(userId)) {
      return res.status(401).json({ success: false, message: "Unauthorized-Please log in to continue." });
    }

    const feed = await UserFeed.findOne({ _id: id, isDeleted: { $ne: true } });
    if (!feed) {
      return res.status(404).json({ success: false, message: "Post Not Found-The requested post doesn't exist." });
    }
    if (feed.author.toString() !== userId) {
      return res.status(403).json({ success: false, message: "Forbidden-You don't have permission to edit this post." });
    }

    feed.title = title || feed.title;
    feed.content = content || feed.content;
    feed.tags = tags || feed.tags;
    feed.media = media || feed.media;
    feed.postType = postType || feed.postType;
    
    const updatedFeed = await feed.save();

    res.status(200).json({
      success: true,
      message: "Post Updated-Your post has been updated successfully.",
      data: updatedFeed
    });
  } catch (error) {
    next(error);
  }
}
export const deleteUserFeed = async (req: any, res: Response, next: NextFunction) => {
  try {
    const { id } = req.params;
    const userId = req.user?.userId;
    if (!userId || !Types.ObjectId.isValid(userId)) {
      return res.status(401).json({ success: false, message: "Unauthorized-Please log in to continue." });
    }

    const feed = await UserFeed.findOne({ _id: id, isDeleted: { $ne: true } });
    if (!feed) {
      return res.status(404).json({ success: false, message: "Post Not Found-The requested post doesn't exist." });
    }
    if (feed.author.toString() !== userId) {
      return res.status(403).json({ success: false, message: "Forbidden-You don't have permission to delete this post." });
    }

    // Soft delete instead of hard delete
    await UserFeed.findByIdAndUpdate(id, { isDeleted: true });

    res.status(200).json({success:true, message: "Post Deleted-Your post has been removed." });
  } catch (error) {
    next(error);
  }
}

// export const getAllUserFeeds = async (req: any, res: Response, next: NextFunction) => {
//   try {
//     const page = Math.max(parseInt(String(req.query.page ?? 1), 10) || 1, 1);
//     const rawLimit = Number(req.query.limit);
//     const limit = Number.isFinite(rawLimit) ? Math.min(Math.max(rawLimit, 1), 100) : 100;
//     const skip = (page - 1) * limit;
//     const roleParam = typeof req.query.role === "string" ? req.query.role : undefined;
//     if (roleParam) {
//       const allowed = Object.values(UserRole);
//       if (!allowed.includes(roleParam as UserRole)) {
//         return res.status(400).json({
//           success: false,
//           message: `Invalid role. Allowed values: ${allowed.join(", ")}`,
//         });
//       }
//     }
//     const pipeline: any[] = [
//       { $lookup: {
//           from: "users",
//           localField: "author",
//           foreignField: "_id",
//           as: "author"
//         }
//       },
//       { $unwind: "$author" },
//     ];

//     if (roleParam) {
//       pipeline.push({ $match: { "author.role": roleParam } });
//     }

//     pipeline.push(
//       { $sort: { createdAt: -1 } },
//       {
//         $facet: {
//           items: [
//             { $skip: skip },
//             { $limit: limit },
//             { $project: {
//                 "__v": 0,
//                 "author.password": 0,
//                 "author.salt": 0,
//                 "author.__v": 0
//               }
//             }
//           ],
//           totalCount: [
//             { $count: "count" }
//           ]
//         }
//       }
//     );

//     const result = await UserFeed.aggregate(pipeline).exec();
//     const items = result?.[0]?.items ?? [];
//     const total = result?.[0]?.totalCount?.[0]?.count ?? 0;

//     return res.status(200).json({
//       success: true,
//       message: "",
//       data: {
//         feeds: items,
//         page,
//         limit,
//         total,
//         totalPages: Math.ceil(total / limit),
//         hasNext: skip + items.length < total,
//         hasPrev: page > 1,
//       },
//     });
//   } catch (error) {
//     next(error);
//   }
// };



export const getAllUserFeeds = async (req: any, res: Response, next: NextFunction) => {
  try {
    const page = Math.max(parseInt(String(req.query.page ?? 1), 10) || 1, 1);
    const rawLimit = Number(req.query.limit);
    const limit = Number.isFinite(rawLimit) ? Math.min(Math.max(rawLimit, 1), 100) : 100;
    const skip = (page - 1) * limit;

    // Get current user ID to exclude posts they've reported
    const currentUserId = req.user?.userId;

    // ✅ Handle multiple roles
    const rolesFromQuery = req.query.role || req.query["role[]"];

const roleParams: string[] = Array.isArray(rolesFromQuery)
  ? rolesFromQuery.map((r: string) => r.trim())
  : typeof rolesFromQuery === "string"
  ? rolesFromQuery.split(",").map((r: string) => r.trim())
  : [];

    const allowed = Object.values(UserRole);
    const invalidRoles = roleParams.filter((r:any) => !allowed.includes(r as UserRole));
    if (invalidRoles.length > 0) {
      return res.status(400).json({
        success: false,
        message: `Invalid roles: ${invalidRoles.join(", ")}. Allowed values: ${allowed.join(", ")}`,
      });
    }

    // ✅ Sorting (only by createdAt)
    const sortOrder =
      typeof req.query.sort === "string" && ["asc", "desc"].includes(req.query.sort.toLowerCase())
        ? req.query.sort.toLowerCase()
        : "desc";

    const pipeline: any[] = [
      // Filter out deleted posts first
      { $match: { isDeleted: { $ne: true } } },
      {
        $lookup: {
          from: "users",
          localField: "author",
          foreignField: "_id",
          as: "author",
        },
      },
      { $unwind: "$author" },
    ];

    // ✅ Match by multiple roles
    if (roleParams.length > 0) {
      pipeline.push({
        $match: { "author.role": { $in: roleParams } },
      });
    }

    // ✅ Exclude posts reported by current user
    if (currentUserId) {
      pipeline.push({
        $lookup: {
          from: "reports",
          let: { feedId: "$_id" },
          pipeline: [
            {
              $match: {
                $expr: {
                  $and: [
                    { $eq: ["$targetId", "$$feedId"] },
                    { $eq: ["$targetType", "post"] },
                    { $eq: ["$reporter", new Types.ObjectId(currentUserId)] }
                  ]
                }
              }
            }
          ],
          as: "reportedByUser"
        }
      });

      pipeline.push({
        $match: {
          "reportedByUser": { $size: 0 }
        }
      });
    }

    pipeline.push(
      { $sort: { createdAt: sortOrder === "asc" ? 1 : -1 } },
      {
        $facet: {
          items: [
            { $skip: skip },
            { $limit: limit },
            {
              $project: {
                __v: 0,
                "author.password": 0,
                "author.salt": 0,
                "author.__v": 0,
                "reportedByUser": 0,
              },
            },
          ],
          totalCount: [{ $count: "count" }],
        },
      }
    );

    const result = await UserFeed.aggregate(pipeline).exec();
    const items = result?.[0]?.items ?? [];
    const total = result?.[0]?.totalCount?.[0]?.count ?? 0;

    return res.status(200).json({
      success: true,
      message: "",
      data: {
        feeds: items,
        page,
        limit,
        total,
        totalPages: Math.ceil(total / limit),
        hasNext: skip + items.length < total,
        hasPrev: page > 1,
      },
    });
  } catch (error) {
    next(error);
  }
};

export const likeUnlikePost = async (req: any, res: Response, next: NextFunction) => {
  try {
    const { id } = req.params;
    const userId = req.user?.userId;
    if (!userId || !Types.ObjectId.isValid(userId)) {
      return res.status(401).json({ success: false, message: "Unauthorized-Please log in to continue." });
    }

    const feed = await UserFeed.findOne({ _id: id, isDeleted: { $ne: true } });
    if (!feed) {
      return res.status(404).json({ success: false, message: "Post Not Found-The requested post doesn't exist." });
    }

    const alreadyLiked = feed.likes.some(
      (id) => id.toString() === userId.toString()
    );

    if (alreadyLiked) {
      feed.likes = feed.likes.filter((id) => id.toString() !== userId.toString());
    } else {
      feed.likes.push(userId);
    }

    await feed.save();

    res.json({
      success: true,
      message:'',
      likes: feed.likes,
      likedByMe: !alreadyLiked,
    });
  } catch (error) {
    next(error);
  }
}






export const sharePost = async (req: any, res: Response) => {
  try {
    const { postId } = req.params;
    const { userIds } = req.body;
    const userId = req.user.userId;

    // Validate postId
    if (!postId || !mongoose.Types.ObjectId.isValid(postId)) {
      return res.status(400).json({
        success: false,
        error: 'Valid post ID is required'
      });
    }

    // Validate userIds
    if (!userIds || !Array.isArray(userIds) || userIds.length === 0) {
      return res.status(400).json({
        success: false,
        error: 'At least one user ID is required'
      });
    }

    // Validate all user IDs
    for (const userIdToShare of userIds) {
      if (!mongoose.Types.ObjectId.isValid(userIdToShare)) {
        return res.status(400).json({
          success: false,
          error: 'Invalid user ID provided'
        });
      }
    }

    // Get current user info
    const currentUser = await User.findById(userId);
    if (!currentUser) {
      return res.status(404).json({
        success: false,
        error: 'Current user not found'
      });
    }

    // Verify all target users exist and remove current user if included
    const validUserIds = userIds.filter(id => id !== userId);
    const targetUsers = await User.find({ _id: { $in: validUserIds } });
    
    if (targetUsers.length !== validUserIds.length) {
      return res.status(404).json({
        success: false,
        error: 'Some target users not found'
      });
    }

    // TODO: Verify that the post exists and user has permission to share it
    // const post = await Post.findById(postId);
    // if (!post) {
    //   return res.status(404).json({
    //     success: false,
    //     error: 'Post not found'
    //   });
    // }

    const shareResults = [];
    const io = getSocketInstance();

    // Process each user
    for (const targetUserId of validUserIds) {
      try {
        // Check if 1v1 chat already exists
        let chat = await Chat.findOne({
          chatType: 'direct',
          participants: { $all: [userId, targetUserId], $size: 2 }
        }).populate('participants', 'name email avatar role');

        // Create new chat if it doesn't exist
        if (!chat) {
          chat = new Chat({
            participants: [userId, targetUserId],
            chatType: 'direct',
            unreadCount: new Map([[userId, 0], [targetUserId, 0]]),
            isArchived: new Map([[userId, false], [targetUserId, false]]),
            isStarred: new Map([[userId, false], [targetUserId, false]]),
            createdBy: userId
          });
          await chat.save();
          await chat.populate('participants', 'name email avatar role');
        }

        const messageText = `<a href="${process.env.APP_URL}/feeds?shareId=${postId}" target="_blank">${process.env.APP_URL}/feeds?shareId=${postId}</a>`;
        // Create share message
        const shareMessage = new Message({
          senderId: userId,
          chatId: chat._id,
          message: messageText,
          messageType: 'text',
          isRead: [userId],
          isDelivered: chat.participants.map(p => p._id),
          isSystemMessage: false,
        });

        await shareMessage.save();
        await shareMessage.populate([
          { path: 'senderId', select: 'name avatar' }
        ]);

        // Update chat
        chat.lastMessage = shareMessage._id as any;
        chat.lastMessageTime = new Date();
        chat.messages.push(shareMessage._id as any);

        // Increment unread count for target user
        const currentUnreadCount = chat.unreadCount.get(targetUserId) || 0;
        chat.unreadCount.set(targetUserId, currentUnreadCount + 1);

        await chat.save();

        // Create notification for target user
        await createNotification(
          `${currentUser.name} shared a post with you`,
          {
            userId: targetUserId,
            sender: userId,
            metadata: {
              chatId: chat._id,
              messageId: shareMessage._id,
              messageType: 'share',
              postId: postId,
              chatType: 'direct'
            },
            isSystem: false
          }
        );

        // Emit socket event to target user
        io.to(targetUserId.toString()).emit('newMessage', {
          chatId: chat._id,
          message: shareMessage,
          chat: {
            _id: chat._id,
            chatType: chat.chatType,
            participant: chat.participants.find((p: any) => p._id.toString() === userId),
            lastMessage: shareMessage,
            lastMessageTime: chat.lastMessageTime,
            unreadCount: chat.unreadCount.get(targetUserId) || 0
          }
        });

        shareResults.push({
          userId: targetUserId,
          chatId: chat._id,
          messageId: shareMessage._id,
          success: true
        });

      } catch (error) {
        console.error(`Error sharing with user ${targetUserId}:`, error);
        shareResults.push({
          userId: targetUserId,
          success: false,
          error: 'Failed to share with this user'
        });
      }
    }

    res.json({
      success: true,
      message: `Post Shared-Your post has been shared successfully.`
    });

  } catch (error) {
    console.error('Share Post Error:', error);
    res.status(500).json({
      success: false,
      error: 'Failed to share post'
    });
  }
};


