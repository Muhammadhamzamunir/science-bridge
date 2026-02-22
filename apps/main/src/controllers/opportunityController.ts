import { NextFunction, Request, Response } from 'express';
import Opportunity from '../models/opportunity';
import opportunityApplication from '../models/opportunityApplication';
import mongoose, { Types } from 'mongoose';
import { createBatchNotification } from '../utils/notification';
import { Notification } from '../models/notification';
import { Network } from '../models/networkModel';

export const createOpportunity = async (req: any, res: Response) => {
  try {
    const {
      title,
      opportunityType,
      description,
      stage,
      status,
      focusArea,
      location,
      collaborationType,
      salary,
      investmentAmount,
      role,
      contactInfo,
      deadline,
      customFields,
    } = req.body;

    if (!req.user) {
      return res.status(400).json({ success:false, message: 'Unauthorized-User authentication is required.' });
    }

    const opportunity = await Opportunity.create({
      title,
      opportunityType,
      description,
      stage,
      status,
      focusArea,
      location,
      collaborationType,
      salary,
      investmentAmount,
      role,
      contactInfo,
      deadline,
      customFields,
      user:req?.user?.userId,
      isDeleted: false,
    });

    //Notification Start
    const authorId = (opportunity.user as Types.ObjectId).toString();
    const networkDoc = await Network.findOne({ author: authorId })
      .select("followers.userId");

    const followerIds: string[] = (networkDoc?.followers ?? [])
      .map(f => f.userId?.toString())
      .filter(Boolean) as string[];

    const recipientIds = followerIds.filter(id => id !== authorId);

    const message = "posted a new opportunity";
     await createBatchNotification(message, {
      userId: recipientIds,             
      sender: req?.user?.userId,                
      isSystem: false,
      metadata: {
        type: "opportunity:new",
        opportunityId: (opportunity._id as Types.ObjectId).toString(),
        opportunityTitle: opportunity.title,
      },
    });
    //Notification End

    res.status(201).json({
        success:true,
        message:'Opportunity Created-Your new opportunity entry has been successfully created.',
        opportunity
    });
  } catch (error) {
    res.status(500).json({ success:false,message: 'Creation Failed-Unable to create opportunity, please try again.', error });
  }
};

export const updateOpportunity = async (req: any, res: Response) => {
  try {
    const { opportunityId } = req.params;
    const {
      title,
      opportunityType,
      description,
      stage,
      status,
      focusArea,
      location,
      collaborationType,
      salary,
      investmentAmount,
      role,
      contactInfo,
      deadline,
      customFields,
    } = req.body;

    if (!req.user) {
      return res.status(400).json({ success: false, message: 'User is required' });
    }

    if (!opportunityId) {
      return res.status(400).json({ success: false, message: 'Opportunity ID is required' });
    }

    const existingOpportunity = await Opportunity.findOne({
      _id: opportunityId,
      user: req.user.userId,
      isDeleted: { $ne: true }
    });

    if (!existingOpportunity) {
      return res.status(404).json({ 
        success: false, 
        message: 'Opportunity not found or you do not have permission to edit this opportunity' 
      });
    }

    const updatedOpportunity = await Opportunity.findByIdAndUpdate(
      opportunityId,
      {
        title,
        opportunityType,
        description,
        stage,
        status,
        focusArea,
        location,
        collaborationType,
        salary,
        investmentAmount,
        role,
        contactInfo,
        deadline,
        customFields,
      },
      { 
        new: true, 
        runValidators: true 
      }
    );

    if (!updatedOpportunity) {
      return res.status(500).json({ 
        success: false, 
        message: 'Updating Opportunity Failed-unable to update this opportunity entry, try again.' 
      });
    }

    res.status(200).json({
      success: true,
      message: 'Opportunity updated successfully-Your changes have been saved.',
      opportunity: updatedOpportunity
    });

  } catch (error) {
    console.error('Error updating opportunity:', error);
    res.status(500).json({ 
      success: false, 
      message: 'Error updating opportunity-unable to update this opportunity entry, try again.', 
      error: error instanceof Error ? error.message : 'Unknown error'
    });
  }
};




// export const getOpportunities = async (req: Request, res: Response) => {
//   try {
//     const userId = (req as any).user?.userId;
//     if (!userId) {
//       return res.status(401).json({ success: false, message: "Unauthorized" });
//     }

//     const page = Math.max(parseInt(String(req.query.page ?? 1), 10) || 1, 1);
//     const rawLimit = Number(req.query.limit);
//     const limit = Number.isFinite(rawLimit) ? Math.min(Math.max(rawLimit, 1), 100) : 10;
//     const skip = (page - 1) * limit;


//     // ✅ sorting
//     const sortOrder =
//       typeof req.query.sort === "string" && ["asc", "desc"].includes(req.query.sort.toLowerCase())
//         ? req.query.sort.toLowerCase()
//         : "desc";

//     const typeParam = typeof req.query.type === "string" ? req.query.type : null;

// let matchStage: any = {};

// if (typeParam) {
//   if (typeParam === "applied_to") {
//     const applied = await opportunityApplication
//       .find({ user: userId })
//       .select("opportunity");

//     const appliedIds = applied.map((a) => a.opportunity);
//     matchStage = { _id: { $in: appliedIds } };
//   } else if (typeParam === "job_opportunity" || typeParam === "investment_opportunity") {
//     matchStage = { opportunityType: typeParam };
//   }
// }

    

//     // ✅ aggregation pipeline
//     const pipeline: any[] = [];

//     if (Object.keys(matchStage).length > 0) {
//       pipeline.push({ $match: matchStage });
//     }

//     pipeline.push(
//       { $sort: { createdAt: sortOrder === "asc" ? 1 : -1 } },
//       {
//         $facet: {
//           items: [
//             { $skip: skip },
//             { $limit: limit },
//             {
//               $lookup: {
//                 from: "users",
//                 localField: "user",
//                 foreignField: "_id",
//                 as: "user",
//               },
//             },
//             { $unwind: "$user" },
//             {
//               $project: {
//                 title: 1,
//                 opportunityType: 1,
//                 description: 1,
//                 stage: 1,
//                 status: 1,
//                 focusArea: 1,
//                 location: 1,
//                 collaborationType: 1,
//                 salary: 1,
//                 role: 1,
//                 investmentAmount: 1,
//                 contactInfo: 1,
//                 deadline: 1,
//                 customFields: 1,
//                 createdAt: 1,
//                 updatedAt: 1,
//                 "user._id": 1,
//                 "user.name": 1,
//                 "user.role": 1,
//                 "user.avatar": 1,
//                 "user.headline": 1,
//               },
//             },
//           ],
//           totalCount: [{ $count: "count" }],
//         },
//       }
//     );

//     const result = await Opportunity.aggregate(pipeline).exec();
//     const items = result?.[0]?.items ?? [];
//     const total = result?.[0]?.totalCount?.[0]?.count ?? 0;

//     return res.status(200).json({
//       success: true,
//       message: "",
//       data: {
//         opportunities: items,
//         page,
//         limit,
//         total,
//         totalPages: Math.ceil(total / limit),
//         hasNext: skip + items.length < total,
//         hasPrev: page > 1,
//       },
//     });
//   } catch (error) {
//     console.error(error);
//     res
//       .status(500)
//       .json({ success: false, message: "Error fetching opportunities", error });
//   }
// };



export const getOpportunities = async (req: Request, res: Response) => {
  try {
    const userId = (req as any).user?.userId;
    if (!userId) {
      return res.status(401).json({ success: false, message: "Unauthorized-Please log in to continue." });
    }

    const page = Math.max(parseInt(String(req.query.page ?? 1), 10) || 1, 1);
    const rawLimit = Number(req.query.limit);
    const limit = Number.isFinite(rawLimit)
      ? Math.min(Math.max(rawLimit, 1), 100)
      : 10;
    const skip = (page - 1) * limit;

    // ✅ sorting
    const sortOrder =
      typeof req.query.sort === "string" &&
      ["asc", "desc"].includes(req.query.sort.toLowerCase())
        ? req.query.sort.toLowerCase()
        : "desc";

    const typeParam = typeof req.query.type === "string" ? req.query.type : null;

    let matchStage: any = { isDeleted: { $ne: true } };

    if (typeParam) {
      if (typeParam === "applied_to") {
        const applied = await opportunityApplication
          .find({ user: userId })
          .select("opportunity");

        const appliedIds = applied.map((a) => a.opportunity);
        matchStage = { _id: { $in: appliedIds } };
      } else if (
        typeParam === "job_opportunity" ||
        typeParam === "investment_opportunity"
      ) {
        matchStage = { opportunityType: typeParam };
      }
    }

    // ✅ aggregation pipeline
    const pipeline: any[] = [];

    if (Object.keys(matchStage).length > 0) {
      pipeline.push({ $match: matchStage });
    }

    pipeline.push(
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
                          { $eq: ["$opportunity", "$$oppId"] },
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
              $addFields: {
                isApplied: { $gt: [{ $size: "$userApplication" }, 0] },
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
              },
            },
          ],
          totalCount: [{ $count: "count" }],
        },
      }
    );

    const result = await Opportunity.aggregate(pipeline).exec();
    const items = result?.[0]?.items ?? [];
    const total = result?.[0]?.totalCount?.[0]?.count ?? 0;

    return res.status(200).json({
      success: true,
      message: "",
      data: {
        opportunities: items,
        page,
        limit,
        total,
        totalPages: Math.ceil(total / limit),
        hasNext: skip + items.length < total,
        hasPrev: page > 1,
      },
    });
  } catch (error) {
    console.error(error);
    res.status(500).json({
      success: false,
      message: "Error fetching opportunities",
      error,
    });
  }
};




export const deleteOpportunity = async (req: any, res: Response, next: NextFunction) => {
  try {
    const { id } = req.params;
    const userId = req.user?.userId;
    if (!userId || !Types.ObjectId.isValid(userId)) {
      return res.status(401).json({ success: false, message: "Unauthorized-Please log in to continue." });
    }

    const opportunity = await Opportunity.findOne({ _id: id, isDeleted: { $ne: true } });
    if (!opportunity) {
      return res.status(404).json({ success: false, message: "Opportunity Not Found-The opportunity doesn't exist." });
    }
    if (opportunity.user?.toString() !== userId) {
      return res.status(403).json({ success: false, message: "Forbidden-You don't have permission to delete this opportunity." });
    }

    await Opportunity.findByIdAndUpdate(id, { isDeleted: true });

    res.status(200).json({success:true, message: "Opportunity Deleted-Your entry has been removed." });
  } catch (error) {
    next(error);
  }
}