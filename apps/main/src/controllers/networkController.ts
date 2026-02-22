import { startSession, Types } from "mongoose";
import {Request, Response, NextFunction} from "express";
import { Network } from "../models/networkModel";
import { User } from "../models/userModel";
import { createNotification } from "../utils/notification";

// export const createFollower = async (req: any, res: Response, next: NextFunction) => {
//   const currentUser = req.user?.userId;
//   const target = req.body?.userId;

//   try {
//     if (currentUser === target) return res.status(400).json({ success:false, currentUserssage:"You cannot follow yourself" });

//     const targetExists = await User.exists({ _id: target });
//     if (!targetExists) return res.status(404).json({ success:false, currentUserssage:"User not found" });

//     const session = await startSession();
//     const now = new Date();
//     await session.withTransaction(async () => {
//       await Network.updateOne(
//         { author: currentUser, "following.userId": { $ne: target } },
//         { $setOnInsert: { author: currentUser }, $push: { following: { userId: target, createdAt: now } } },
//         { upsert: true, session }
//       );

//       await Network.updateOne(
//         { author: target, "followers.userId": { $ne: currentUser } },
//         { $setOnInsert: { author: target }, $push: { followers: { userId: currentUser, createdAt: now } } },
//         { upsert: true, session }
//       );
//     });
//     session.endSession();

//     return res.status(200).json({ success: true, message: "Followed successfully" });
//   } catch (err) {
//     res.status(500).json({ success: false, message: 'Error creating follower', err });
//   }
// };


export const createFollower = async (req: any, res: Response, next: NextFunction) => {
  const currentUser = req.user?.userId;
  const target = req.body?.userId;

  try {
    if (currentUser === target)
      return res.status(400).json({ success: false, message: "You cannot follow yourself" });

    const targetExists = await User.exists({ _id: target });
    if (!targetExists)
      return res.status(404).json({ success: false, message: "User not found" });

    const now = new Date();

    // Update following
    await Network.updateOne(
      { author: currentUser, "following.userId": { $ne: target } },
      {
        $setOnInsert: { author: currentUser },
        $push: { following: { userId: target, createdAt: now } },
      },
      { upsert: true }
    );

    // Update followers
    await Network.updateOne(
      { author: target, "followers.userId": { $ne: currentUser } },
      {
        $setOnInsert: { author: target },
        $push: { followers: { userId: currentUser, createdAt: now } },
      },
      { upsert: true }
    );

    createNotification("Started Following You",{userId:target,sender:currentUser})

    return res.status(200).json({ success: true, message: "Followed successfully" });
  } catch (err) {
    res.status(500).json({ success: false, message: "Error creating follower", err });
  }
};


export const unfollow = async (req: any, res: Response, next: NextFunction) => {
  const currentUser = req.user?.userId;
  const target = req.body?.userId;

  try {
    if (currentUser === target)
      return res.status(400).json({ success: false, message: "You cannot unfollow yourself" });

    // Remove from following
    await Network.updateOne(
      { author: currentUser },
      { $pull: { following: { userId: target } } }
    );

    // Remove from followers
    await Network.updateOne(
      { author: target },
      { $pull: { followers: { userId: currentUser } } }
    );

    return res.status(200).json({ success: true, message: "Unfollowed successfully" });
  } catch (err) {
    res.status(500).json({ success: false, message: "Error unfollowing", err });
  }
};


export const getMyFollowersAndFollowing = async (req: any, res: Response, next: NextFunction) => {
  const currentUser = req?.user?.userId;
  const { sort } = req.query; // e.g. "admin" | "user" | "all"

  try {
    const doc = await Network.findOne({ author: currentUser })
      .populate("followers.userId", "name email role avatar headline")
      .populate("following.userId", "name email role avatar headline")
      .lean();

    let followers = doc?.followers || [];
    let following = doc?.following || [];

    if (sort && sort !== "all") {
      followers = followers.filter((f: any) => f?.userId?.role === sort);
      following = following.filter((f: any) => f?.userId?.role === sort);
    }

    return res.status(200).json({
      success: true,
      message: "",
      data: {
        followers,
        following,
      },
    });
  } catch (err) {
    res
      .status(500)
      .json({ success: false, message: "Error getting followers and following list", err });
  }
};


export const getSuggestedUsers = async (req: any, res: Response, next: NextFunction) => {
  const currentUser = req.user?.userId;

  try {
    const page = parseInt(req.query.page) || 1;
    const limit = parseInt(req.query.limit) || 5;
    const skip = (page - 1) * limit;

    // find network doc for current user
    const network = await Network.findOne({ author: currentUser }).lean();
    const followingIds = network?.following.map(f => f.userId.toString()) || [];

    // count total suggestions
    const total = await User.countDocuments({
      _id: { $nin: [currentUser, ...followingIds] }
    });

    // get paginated suggestions
    const suggestions = await User.find({
      _id: { $nin: [currentUser, ...followingIds] }
    })
      .select('name email role avatar location headline')
      .skip(skip)
      .limit(limit)
      .lean();

    return res.status(200).json({
      success: true,
      message: '',
      data: suggestions,
      pagination: {
        total,
        page,
        limit,
        totalPages: Math.ceil(total / limit),
      },
    });
  } catch (err) {
    res.status(500).json({ success: false, message: 'Error fetching suggestions', err });
  }
};




export const getUsersFollowersDetails = async (req: Request, res: Response, next: NextFunction) => {
  const { userIds } = req.body;

  try {
    if (!Array.isArray(userIds) || userIds.length === 0) {
      return res.status(200).json({ success: true, message: "", data:[] });
    }

    // Fetch user details
    const users = await User.find({ _id: { $in: userIds } })
      .select("name email avatar role headline")
      .lean();

    // Fetch followers for all users in one go
    const networks = await Network.find({ author: { $in: userIds } })
      .populate("followers.userId", "name email avatar role headline")
      .lean();

    // Map followers to corresponding users
    const userData = users.map(user => {
      const network = networks.find(n => n.author.toString() === user._id.toString());
      return {
        ...user,
        followers: network?.followers || [],
      };
    });

    return res.status(200).json({
      success: true,
      message: "",
      data: userData,
    });
  } catch (err) {
    res.status(500).json({
      success: false,
      message: "Error fetching user details",
      err,
    });
  }
};