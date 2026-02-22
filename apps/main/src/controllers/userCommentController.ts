import { Request, Response, NextFunction } from "express";
import { UserComment } from "../models/userCommentModel";
import { UserFeed } from "../models/userFeedModel";
import { Types } from "mongoose";
import { createNotification } from "../utils/notification";

export const createUserComment = async (req: any, res: Response, next: NextFunction) => {
  try {
    const { content, postId, parentCommentId, media } = req.body;
    const userId = req.user?.userId; 

    if (!userId) {
      return res.status(401).json({ success: false, message: "Unauthorized-Please log in to continue." });
    }

    if (!postId || !content?.trim()) {
      return res.status(400).json({ success: false, message: "Missing Fields-Post ID and content are required." });
    }
    const post = await UserFeed.findById(postId);
    if (!post) {
      return res.status(404).json({ success: false, message: "Post Not Found-The post you're trying to comment on doesn't exist." });
    }
    const comment = await UserComment.create({
      postId,
      author: userId,
      content: content.trim(),
      parentCommentId: parentCommentId || undefined,
      media: media || [],
      isDeleted: false
    });
    if (!parentCommentId) {
      await UserFeed.findByIdAndUpdate(postId, { $push: { comments: comment._id } });
    }
    if (post.author && post.author.toString() !== userId) {
      // Notification Start
      await createNotification(`commented on your post: ${post.title}`, {
        userId: post.author,
        sender: userId,
        isSystem: false,
        metadata: {
          type: "post:comment",
          postId: post._id,
          commentId: comment._id,
          content: comment.content,
        },
      });
    }

    const populatedComment = await UserComment.findById(comment._id)
      .populate("author", "name role avatar headline"); 

    return res.status(201).json({
      status:true,
      message: "",
      comment:populatedComment
    });
  } catch (error) {
    console.error("Error creating user comment:", error);
    next(error);
  }
};


export const getPostComments = async (req: Request, res: Response, next: NextFunction) => {
  try {
    const { id } = req.params;

    if (!id) {
      return res.status(400).json({ success: false, message: "Missing Field-Post ID is required." });
    }

    // check if post exists (optional, but safer)
    const post = await UserFeed.findById(id);
    if (!post) {
      return res.status(404).json({ success: false, message: "Post Not Found-The post doesn't exist." });
    }
    

    // fetch comments, newest first
    const comments = await UserComment.find({ postId:id, parentCommentId: null, isDeleted: { $ne: true } })
      .populate("author", "name role avatar headline") // only return required fields
      .sort({ createdAt: -1 });

    return res.status(200).json({
      success: true,
      count: comments.length,
      comments
    });
  } catch (error) {
    console.error("Error fetching post comments:", error);
    next(error);
  }
};

export const deleteComment = async (req: any, res: Response) => {
  try {
    const commentId = req.params.id;
    const userId = req.user?.userId;

    if (!commentId || !Types.ObjectId.isValid(commentId)) {
      return res.status(400).json({ success: false, message: "Invalid Comment-The comment ID is not valid." });
    }

    // Fetch the comment first
    const comment = await UserComment.findOne({ _id: commentId, isDeleted: { $ne: true } });
    if (!comment) {
      return res.status(404).json({ success: false, message: "Comment Not Found-The comment doesn't exist." });
    }

    // Check if logged-in user is the author
    if (comment.author.toString() !== userId) {
      return res.status(403).json({ success: false, message: "Forbidden-You don't have permission to delete this comment." });
    }

    await UserComment.findByIdAndUpdate(commentId, { isDeleted: true });

    await UserFeed.findByIdAndUpdate(comment.postId, {
      $pull: { comments: comment._id }
    });

    return res.status(200).json({
      success: true,
      message: "Comment Deleted-Your comment has been removed.",
      data: comment,
    });
  } catch (error) {
    return res.status(500).json({ success: false, message: "Deletion Failed-Unable to delete comment, please try again.", error });
  }
};

