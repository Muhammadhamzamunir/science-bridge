import { Request, Response } from 'express';
import { User } from '../models/userModel';
import Opportunity from '../models/opportunity';
import Funding from '../models/funding';
import { UserFeed } from '../models/userFeedModel';
import { SavedItem } from '../models/savedItem';
import OpportunityApplication from '../models/opportunityApplication';
import FundingApplication from '../models/fundingApplication';
import mongoose from 'mongoose';

export const globalSearch = async (req: Request, res: Response) => {
  try {
    const userId = (req as any).user?.userId;
    if (!userId) {
      return res.status(401).json({ success: false, message: "Unauthorized" });
    }

    const page = Math.max(parseInt(String(req.query.page ?? 1), 10) || 1, 1);
    const rawLimit = Number(req.query.limit);
    const limit = Number.isFinite(rawLimit)
      ? Math.min(Math.max(rawLimit, 1), 100)
      : 10;
    const skip = (page - 1) * limit;

    const searchQuery = typeof req.query.q === "string" ? req.query.q.trim() : "";
    const typeParam = typeof req.query.type === "string" ? req.query.type.trim() : "";

    // Sorting
    const sortOrder =
      typeof req.query.sort === "string" &&
      ["asc", "desc"].includes(req.query.sort.toLowerCase())
        ? req.query.sort.toLowerCase()
        : "desc";

    let result: any = {
      items: [],
      total: 0
    };

    switch (typeParam) {
      case "users":
        result = await searchUsers(searchQuery, skip, limit, sortOrder,userId);
        break;
      case "opportunities":
        result = await searchOpportunities(searchQuery, skip, limit, sortOrder, userId);
        break;
      case "fundings":
        result = await searchFundings(searchQuery, skip, limit, sortOrder, userId);
        break;
      case "feeds":
        result = await searchFeeds(searchQuery, skip, limit, sortOrder, userId);
        break;
      default:
        return res.status(400).json({
          success: false,
          message: "Invalid type parameter. Allowed values: users, opportunities, fundings, feeds"
        });
    }

    return res.status(200).json({
      success: true,
      message: "",
      data: {
        [typeParam]: result.items,
        page,
        limit,
        total: result.total,
        totalPages: Math.ceil(result.total / limit),
        hasNext: skip + result.items.length < result.total,
        hasPrev: page > 1,
      },
    });

  } catch (error) {
    console.error(error);
    res.status(500).json({
      success: false,
      message: "Error performing global search",
      error,
    });
  }
};

// const searchUsers = async (searchQuery: string, skip: number, limit: number, sortOrder: string) => {
//   const matchStage: any = {};
  
//   if (searchQuery) {
//     matchStage.$or = [
//       { name: { $regex: searchQuery, $options: "i" } },
//       { email: { $regex: searchQuery, $options: "i" } },
//       { headline: { $regex: searchQuery, $options: "i" } },
//       { location: { $regex: searchQuery, $options: "i" } }
//     ];
//   }

//   const pipeline:any = [
//     ...(Object.keys(matchStage).length > 0 ? [{ $match: matchStage }] : []),
//     { $sort: { createdAt: sortOrder === "asc" ? 1 : -1 } },
//     {
//       $facet: {
//         items: [
//           { $skip: skip },
//           { $limit: limit },
//           {
//             $project: {
//               name: 1,
//               email: 1,
//               role: 1,
//               location: 1,
//               headline: 1,
//               avatar: 1,
//               isVerified: 1,
//               createdAt: 1,
//             },
//           },
//         ],
//         totalCount: [{ $count: "count" }],
//       },
//     },
//   ];

//   const result = await User.aggregate(pipeline).exec();
//   return {
//     items: result?.[0]?.items ?? [],
//     total: result?.[0]?.totalCount?.[0]?.count ?? 0,
//   };
// };

const searchUsers = async (
  searchQuery: string,
  skip: number,
  limit: number,
  sortOrder: string,
  userId: string
) => {
  const matchStage: any = {};

  if (searchQuery) {
    matchStage.$or = [
      { name: { $regex: searchQuery, $options: "i" } },
      { email: { $regex: searchQuery, $options: "i" } },
      { headline: { $regex: searchQuery, $options: "i" } },
      { location: { $regex: searchQuery, $options: "i" } },
    ];
  }

  // Exclude current user
  matchStage._id = { $ne: new mongoose.Types.ObjectId(userId) };

  const pipeline: any = [
    { $match: matchStage },
    { $sort: { createdAt: sortOrder === "asc" ? 1 : -1 } },
    {
      $facet: {
        items: [
          { $skip: skip },
          { $limit: limit },

          // ✅ Lookup current user's network to check if they follow target user
          {
            $lookup: {
              from: "networks",
              let: { targetUserId: "$_id" },
              pipeline: [
                {
                  $match: {
                    $expr: {
                      $eq: ["$author", new mongoose.Types.ObjectId(userId)],
                    },
                  },
                },
                {
                  $project: {
                    isFollowing: {
                      $in: ["$$targetUserId", "$following.userId"],
                    },
                  },
                },
                { $limit: 1 },
              ],
              as: "currentUserNetwork",
            },
          },

          // ✅ Lookup target user's network to check if they follow back
          {
            $lookup: {
              from: "networks",
              let: { targetUserId: "$_id" },
              pipeline: [
                {
                  $match: {
                    $expr: { $eq: ["$author", "$$targetUserId"] },
                  },
                },
                {
                  $project: {
                    followsCurrentUser: {
                      $in: [new mongoose.Types.ObjectId(userId), "$following.userId"],
                    },
                  },
                },
                { $limit: 1 },
              ],
              as: "targetUserNetwork",
            },
          },

          // ✅ Flatten fields
          {
            $addFields: {
              isFollowing: {
                $ifNull: [{ $arrayElemAt: ["$currentUserNetwork.isFollowing", 0] }, false],
              },
              followsMe: {
                $ifNull: [{ $arrayElemAt: ["$targetUserNetwork.followsCurrentUser", 0] }, false],
              },
            },
          },

          // ✅ Determine followStatus
          {
            $addFields: {
              followStatus: {
                $cond: {
                  if: "$isFollowing",
                  then: "following",
                  else: {
                    $cond: {
                      if: "$followsMe",
                      then: "follow_back",
                      else: "follow",
                    },
                  },
                },
              },
            },
          },

          // ✅ Final projection
          {
            $project: {
              name: 1,
              email: 1,
              role: 1,
              location: 1,
              headline: 1,
              avatar: 1,
              isVerified: 1,
              createdAt: 1,
              isFollowing: 1,
              followsMe: 1,
              followStatus: 1,
            },
          },
        ],

        totalCount: [{ $match: matchStage }, { $count: "count" }],
      },
    },
  ];

  const result = await User.aggregate(pipeline).exec();
  return {
    items: result?.[0]?.items ?? [],
    total: result?.[0]?.totalCount?.[0]?.count ?? 0,
  };
};


const searchOpportunities = async (searchQuery: string, skip: number, limit: number, sortOrder: string, userId: string) => {
  const matchStage: any = {};
  
  if (searchQuery) {
    matchStage.$or = [
      { title: { $regex: searchQuery, $options: "i" } },
      { description: { $regex: searchQuery, $options: "i" } },
      { focusArea: { $regex: searchQuery, $options: "i" } },
      { location: { $regex: searchQuery, $options: "i" } },
      { role: { $regex: searchQuery, $options: "i" } },
      { opportunityType: { $regex: searchQuery, $options: "i" } },
      { stage: { $regex: searchQuery, $options: "i" } },
      { collaborationType: { $regex: searchQuery, $options: "i" } }
    ];
  }

  const pipeline:any = [
    ...(Object.keys(matchStage).length > 0 ? [{ $match: matchStage }] : []),
    { $sort: { createdAt: sortOrder === "asc" ? 1 : -1 } },
    {
      $facet: {
        items: [
          { $skip: skip },
          { $limit: limit },
          {
            $lookup: {
              from: "users",
              localField: "user",
              foreignField: "_id",
              as: "user",
            },
          },
          { $unwind: "$user" },
          {
            $lookup: {
              from: "opportunityapplications",
              let: { oppId: "$_id" },
              pipeline: [
                {
                  $match: {
                    $expr: {
                      $and: [
                        { $eq: ["$opportunity", "$oppId"] },
                        {
                          $eq: [
                            "$user",
                            new mongoose.Types.ObjectId(userId),
                          ],
                        },
                      ],
                    },
                  },
                },
                { $limit: 1 },
              ],
              as: "userApplication",
            },
          },
          {
            $lookup: {
              from: "saveditems",
              let: { oppId: "$_id" },
              pipeline: [
                {
                  $match: {
                    $expr: {
                      $and: [
                        { $eq: ["$itemId", "$$oppId"] },
                        { $eq: ["$userId", new mongoose.Types.ObjectId(userId)] },
                        { $eq: ["$module", "opportunity"] }
                      ],
                    },
                  },
                },
                { $limit: 1 },
              ],
              as: "userSave",
            },
          },
          {
            $addFields: {
              isApplied: { $gt: [{ $size: "$userApplication" }, 0] },
              savedByMe: { $gt: [{ $size: "$userSave" }, 0] },
            },
          },
          {
            $project: {
              title: 1,
              opportunityType: 1,
              description: 1,
              stage: 1,
              status: 1,
              focusArea: 1,
              location: 1,
              collaborationType: 1,
              salary: 1,
              role: 1,
              investmentAmount: 1,
              contactInfo: 1,
              deadline: 1,
              customFields: 1,
              createdAt: 1,
              updatedAt: 1,
              "user._id": 1,
              "user.name": 1,
              "user.role": 1,
              "user.avatar": 1,
              "user.headline": 1,
              isApplied: 1,
              savedByMe: 1,
            },
          },
        ],
        totalCount: [{ $count: "count" }],
      },
    },
  ];

  const result = await Opportunity.aggregate(pipeline).exec();
  return {
    items: result?.[0]?.items ?? [],
    total: result?.[0]?.totalCount?.[0]?.count ?? 0,
  };
};

const searchFundings = async (searchQuery: string, skip: number, limit: number, sortOrder: string, userId: string) => {
  const matchStage: any = {};
  
  if (searchQuery) {
    matchStage.$or = [
      { title: { $regex: searchQuery, $options: "i" } },
      { description: { $regex: searchQuery, $options: "i" } },
      { focusArea: { $regex: searchQuery, $options: "i" } },
      { location: { $regex: searchQuery, $options: "i" } },
      { type: { $regex: searchQuery, $options: "i" } },
      { stage: { $regex: searchQuery, $options: "i" } },
      { applicationMethod: { $regex: searchQuery, $options: "i" } }
    ];
  }

  const pipeline:any = [
    ...(Object.keys(matchStage).length > 0 ? [{ $match: matchStage }] : []),
    { $sort: { createdAt: sortOrder === "asc" ? 1 : -1 } },
    {
      $facet: {
        items: [
          { $skip: skip },
          { $limit: limit },
          {
            $lookup: {
              from: "users",
              localField: "user",
              foreignField: "_id",
              as: "user",
            },
          },
          { $unwind: "$user" },
          {
            $lookup: {
              from: "fundingapplications",
              let: { fundingId: "$_id" },
              pipeline: [
                {
                  $match: {
                    $expr: {
                      $and: [
                        { $eq: ["$funding", "$fundingId"] },
                        {
                          $eq: [
                            "$user",
                            new mongoose.Types.ObjectId(userId),
                          ],
                        },
                      ],
                    },
                  },
                },
                { $limit: 1 },
              ],
              as: "userApplication",
            },
          },
          {
            $lookup: {
              from: "saveditems",
              let: { fundingId: "$_id" },
              pipeline: [
                {
                  $match: {
                    $expr: {
                      $and: [
                        { $eq: ["$itemId", "$$fundingId"] },
                        { $eq: ["$userId", new mongoose.Types.ObjectId(userId)] },
                        { $eq: ["$module", "funding"] }
                      ],
                    },
                  },
                },
                { $limit: 1 },
              ],
              as: "userSave",
            },
          },
          {
            $addFields: {
              isApplied: { $gt: [{ $size: "$userApplication" }, 0] },
              savedByMe: { $gt: [{ $size: "$userSave" }, 0] },
            },
          },
          {
            $project: {
              title: 1,
              applicationMethod: 1,
              description: 1,
              stage: 1,
              focusArea: 1,
              location: 1,
              fundingAmount: 1,
              externalLink: 1,
              deadline: 1,
              type: 1,
              customFields: 1,
              createdAt: 1,
              updatedAt: 1,
              "user._id": 1,
              "user.name": 1,
              "user.role": 1,
              "user.avatar": 1,
              "user.headline": 1,
              isApplied: 1,
              savedByMe: 1,
            },
          },
        ],
        totalCount: [{ $count: "count" }],
      },
    },
  ];

  const result = await Funding.aggregate(pipeline).exec();
  return {
    items: result?.[0]?.items ?? [],
    total: result?.[0]?.totalCount?.[0]?.count ?? 0,
  };
};

const searchFeeds = async (searchQuery: string, skip: number, limit: number, sortOrder: string, userId: string) => {
  const matchStage: any = {};
  
  if (searchQuery) {
    matchStage.$or = [
      { title: { $regex: searchQuery, $options: "i" } },
      { content: { $regex: searchQuery, $options: "i" } },
      { tags: { $regex: searchQuery, $options: "i" } },
      { postType: { $regex: searchQuery, $options: "i" } },
      { patentNumber: { $regex: searchQuery, $options: "i" } },
      { grantNumber: { $regex: searchQuery, $options: "i" } }
    ];
  }

  const pipeline:any = [
    {
      $lookup: {
        from: "users",
        localField: "author",
        foreignField: "_id",
        as: "author",
      },
    },
    { $unwind: "$author" },
    ...(Object.keys(matchStage).length > 0 ? [{ $match: matchStage }] : []),
    { $sort: { createdAt: sortOrder === "asc" ? 1 : -1 } },
    {
      $facet: {
        items: [
          { $skip: skip },
          { $limit: limit },
          {
  $lookup: {
    from: "saveditems",
    let: { postId: "$_id" }, // pass current post id
    pipeline: [
      {
        $match: {
          $expr: {
            $and: [
              { $eq: ["$itemId", "$$postId"] }, // ✅ use $$postId
              { $eq: ["$userId", new mongoose.Types.ObjectId(userId)] },
              { $eq: ["$module", "post"] }
            ]
          }
        }
      },
      { $limit: 1 }
    ],
    as: "userSave"
  }
},
          {
            $addFields: {
              likedByMe: {
                $in: [new mongoose.Types.ObjectId(userId), "$likes"]
              },
              savedByMe: { $gt: [{ $size: "$userSave" }, 0] },
            },
          },
          {
            $project: {
              title: 1,
              content: 1,
              postType: 1,
              media: 1,
              tags: 1,
              likes: 1,
              comments: 1,
              patentNumber: 1,
              grantNumber: 1,
              createdAt: 1,
              updatedAt: 1,
              "author._id": 1,
              "author.name": 1,
              "author.role": 1,
              "author.avatar": 1,
              "author.headline": 1,
              likedByMe: 1,
              savedByMe: 1,
            },
          },
        ],
        totalCount: [{ $count: "count" }],
      },
    },
  ];

  const result = await UserFeed.aggregate(pipeline).exec();
  return {
    items: result?.[0]?.items ?? [],
    total: result?.[0]?.totalCount?.[0]?.count ?? 0,
  };
};