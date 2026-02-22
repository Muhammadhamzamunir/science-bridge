import { NextFunction, Request, Response } from 'express';
import Funding from '../models/funding';
import fundingApplication from '../models/fundingApplication';
import mongoose from 'mongoose';
import { Types } from 'mongoose';
import { Network } from '../models/networkModel';
import { createBatchNotification } from '../utils/notification';

export const createFunding = async (req: any, res: Response) => {
  try {
    const {
      title,
      applicationMethod,
      description,
      stage,
      focusArea,
      location,
      fundingAmount,
      externalLink,
      deadline,
      customFields,
    } = req.body;

    if (!req.user) {
      return res.status(400).json({ success:false, message: 'Unauthorized-User authentication is required.' });
    }

    const funding = await Funding.create({
      title,
      applicationMethod,
      description,
      stage,
      focusArea,
      location,
      fundingAmount,
      externalLink,
      type:'internal',
      deadline,
      customFields,
      user:req?.user?.userId,
      isDeleted: false,
    });


    //Notification Start
        const authorId = req?.user?.userId;
        const networkDoc = await Network.findOne({ author: authorId })
          .select("followers.userId");
    
        const followerIds: string[] = (networkDoc?.followers ?? [])
          .map(f => f.userId?.toString())
          .filter(Boolean) as string[];
    
        const recipientIds = followerIds.filter(id => id !== authorId);
    
        const message = "posted a new funding";
         await createBatchNotification(message, {
          userId: recipientIds,             
          sender: req?.user?.userId,                
          isSystem: false,
          metadata: {
            type: "funding:new",
            fundingId: (funding._id as Types.ObjectId).toString(),
            fundingTitle: funding.title,
          },
        });
        //Notification End

    res.status(201).json({
        success:true,
        message:'Funding Created-Your new funding entry has been successfully created.',
        funding
    });
  } catch (error) {
    res.status(500).json({ success:false,message: 'Creation Failed-Unable to create funding, please try again.', error });
  }
};

export const updateFunding = async (req: any, res: Response) => {
  try {
    const { fundingId } = req.params;
    const {
      title,
      applicationMethod,
      description,
      stage,
      focusArea,
      location,
      fundingAmount,
      externalLink,
      deadline,
      customFields,
    } = req.body;

    if (!req.user) {
      return res.status(400).json({ success: false, message: 'User is required' });
    }

    if (!fundingId) {
      return res.status(400).json({ success: false, message: 'Funding ID is required' });
    }
    const existingFunding = await Funding.findOne({
      _id: fundingId,
      user: req.user.userId,
      isDeleted: { $ne: true }
    });

    if (!existingFunding) {
      return res.status(404).json({ 
        success: false, 
        message: 'Funding not found or you do not have permission to edit this funding' 
      });
    }
    const updatedFunding = await Funding.findByIdAndUpdate(
      fundingId,
      {
        title,
        applicationMethod,
        description,
        stage,
        focusArea,
        location,
        fundingAmount,
        externalLink,
        deadline,
        customFields,
      },
      { 
        new: true, 
        runValidators: true 
      }
    );

    if (!updatedFunding) {
      return res.status(500).json({ 
        success: false, 
        message: 'Updating Funding Failed-unable to update this funding entry, try again.' 
      });
    }

    res.status(200).json({
      success: true,
      message: 'Funding updated successfully-Your changes have been saved.',
      funding: updatedFunding
    });

  } catch (error) {
    console.error('Error updating funding:', error);
    res.status(500).json({ 
      success: false, 
      message: 'Error updating funding-unable to update this funding entry, try again.', 
      error: error instanceof Error ? error.message : 'Unknown error'
    });
  }
};



// export const getFundings = async (req: Request, res: Response) => {
//   try {
//     const userId = (req as any).user?.userId;
//     if (!userId) {
//       return res.status(401).json({ success: false, message: "Unauthorized" });
//     }

//     const page = Math.max(parseInt(String(req.query.page ?? 1), 10) || 1, 1);
//     const rawLimit = Number(req.query.limit);
//     const limit = Number.isFinite(rawLimit)
//       ? Math.min(Math.max(rawLimit, 1), 100)
//       : 10;
//     const skip = (page - 1) * limit;

//     // single type from frontend
//     const typeParam = typeof req.query.type === "string" ? req.query.type.trim() : "";

//     // sort order
//     const sortOrder =
//       typeof req.query.sort === "string" &&
//       ["asc", "desc"].includes(req.query.sort.toLowerCase())
//         ? req.query.sort.toLowerCase()
//         : "desc";

//     let matchStage: any = {};

//     if (typeParam) {
//       if (typeParam === "accelerated_program") {
//         matchStage = { type: "accelerated_program" };
//       } else if (typeParam === "grants") {
//         matchStage = { type: "grants" };
//       } 
//       else if (typeParam === "internal") {
//         matchStage = { type: "internal" };
//       }
//       else if (typeParam === "me") {
//         matchStage = { user:  new mongoose.Types.ObjectId(userId) };
//       } else if (typeParam === "applied_to") {
//         // get fundings user has applied to
//         const applied = await fundingApplication
//           .find({ user: userId })
//           .populate("funding", "_id");

//         const appliedIds = applied.map((a: any) => a.funding._id);

//         if (appliedIds.length > 0) {
//           matchStage = { _id: { $in: appliedIds } };
//         } else {
//           // no matches, return empty right away
//           return res.status(200).json({
//             success: true,
//             message: "",
//             data: {
//               fundings: [],
//               page,
//               limit,
//               total: 0,
//               totalPages: 0,
//               hasNext: false,
//               hasPrev: page > 1,
//             },
//           });
//         }
//       }
//     }

//     // build pipeline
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
//                 applicationMethod: 1,
//                 description: 1,
//                 stage: 1,
//                 focusArea: 1,
//                 location: 1,
//                 fundingAmount: 1,
//                 externalLink: 1,
//                 deadline: 1,
//                 type: 1,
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

//     const result = await Funding.aggregate(pipeline).exec();
//     const items = result?.[0]?.items ?? [];
//     const total = result?.[0]?.totalCount?.[0]?.count ?? 0;

//     return res.status(200).json({
//       success: true,
//       message: "",
//       data: {
//         fundings: items,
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
//       .json({ success: false, message: "Error fetching fundings", error });
//   }
// };

// --- helpers for customFields filtering ---

// ---- helpers: normalize query keys/values ----

const escapeRegex = (s: string) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");

// LIKE-style regex (OR over tokens)
const makeLikeRegex = (s: string, opts: { ignoreUnits?: boolean; minWordLen?: number; keep2LetterCaps?: boolean; keepStageLetters?: boolean } = {}) => {
  const { ignoreUnits = false, minWordLen = 3, keep2LetterCaps = false, keepStageLetters = false } = opts;
  if (!s) return /a^/i;
  const STOP = new Set(["month","months","week","weeks","day","days","year","years"]);
  const raw = s.match(/[A-Za-z]+|\d+(?:\.\d+)?/g) ?? [];
  const tokens = raw.filter(tok => {
    const lower = tok.toLowerCase();
    if (/\d/.test(tok)) return true;
    if (ignoreUnits && STOP.has(lower)) return false;
    if (keep2LetterCaps && /^[A-Z]{2}$/.test(tok)) return true;   // UK, US, EU
    if (keepStageLetters && /^[A-Z]$/.test(tok)) return true;     // Series A/B/C
    return tok.length >= minWordLen;
  });
  if (!tokens.length) return new RegExp(escapeRegex(s), "i");
  return new RegExp(tokens.map(t => escapeRegex(t)).join("|"), "i");
};

const makeDurationRegex = (s: string) => {
  const trimmed = (s || "").trim();
  if (!trimmed) return /a^/i;

  // Support singular/plural and common abbreviations
  const unitMap: Record<string, string[]> = {
    day: ["day", "days", "d"],
    week: ["week", "weeks", "wk", "wks", "w"],
    month: ["month", "months", "mo", "mos", "mth", "mths"],
    year: ["year", "years", "yr", "yrs", "y"],
  };

  // Extract numbers and potential unit tokens from input
  const numberParts = trimmed.match(/\d+(?:\.\d+)?/g) ?? [];
  const wordParts = trimmed.match(/[A-Za-z]+/g) ?? [];
  const unitsRequested = new Set<string>(wordParts.map(w => w.toLowerCase()));

  // Determine which unit families to enforce, if any were mentioned
  const wantedUnitFamilies = new Set<string>();
  for (const [family, variants] of Object.entries(unitMap)) {
    for (const v of variants) {
      if (unitsRequested.has(v)) {
        wantedUnitFamilies.add(family);
        break;
      }
    }
  }

  // If no numbers found, fallback to like-regex but keep units to allow matching unit words
  if (!numberParts.length) {
    return makeLikeRegex(trimmed, { ignoreUnits: false, minWordLen: 2 });
  }

  const numAlt = numberParts.map(escapeRegex).join("|");

  // Build unit alternatives based on requested families (or all if none specified)
  const selectedUnits: string[] = [];
  for (const [family, variants] of Object.entries(unitMap)) {
    if (wantedUnitFamilies.size === 0 || wantedUnitFamilies.has(family)) {
      selectedUnits.push(...variants);
    }
  }

  const unitAlt = selectedUnits.map(escapeRegex).join("|");

  // Match patterns like:
  // - "3 weeks", "3wk", "3 w", "3-month"
  // - also allow ranges like "3-6 months" by at least matching one number before the unit
  // We also allow optional whitespace or hyphen between number and unit
  // Start boundary: start or non-digit; End boundary: word boundary to avoid partials
  const wsp = "[\\s\\x{A0}]*"; // regular or non-breaking spaces (PCRE2-safe)
  const pattern = unitAlt
    ? `(?:^|[^0-9])(?:${numAlt})(?:${wsp}(?:-|–|~|to)${wsp}\d+(?:\\.\\d+)?)?${wsp}(?:${unitAlt})\\b`
    : `(?:^|[^0-9])(?:${numAlt})\\b`;

  return new RegExp(pattern, "i");
};

// normalize key variants: fundingType, funding_type, funding-type, FundingType, etc.
const normKey = (k: string) => k.toLowerCase().replace(/[\s_\-]/g, "");
const keyVariants = (camel: string) => {
  const snake = camel.replace(/([a-z])([A-Z])/g, "$1_$2").toLowerCase();   // funding_type
  const kebab = snake.replace(/_/g, "-");                                   // funding-type
  const lower = camel.toLowerCase();
  const upper = camel.toUpperCase();
  return [camel, snake, kebab, lower, upper];
};

// read value from req.query with robust key lookup + array/bracket support
const readQueryVal = (query: Record<string, any>, camelKey: string): string => {
  // 1) exact/variant match
  for (const v of keyVariants(camelKey)) {
    if (query[v] != null) return Array.isArray(query[v]) ? query[v].join(" ") : String(query[v]);
  }
  // 2) normalized match (ignore separators)
  const want = normKey(camelKey);
  for (const [k, v] of Object.entries(query)) {
    if (normKey(k) === want) return Array.isArray(v) ? v.join(" ") : String(v);
  }
  // 3) bracketed forms like filters[duration]
  if (query["filters"] && typeof query["filters"] === "object") {
    const sub = query["filters"] as Record<string, any>;
    for (const [k, v] of Object.entries(sub)) {
      if (normKey(k) === want) return Array.isArray(v) ? v.join(" ") : String(v);
    }
  }
  return "";
};



export const getFundings = async (req: Request, res: Response) => {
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

    // single type from frontend
    const typeParam = typeof req.query.type === "string" ? req.query.type.trim() : "";

    // sort order
    const sortOrder =
      typeof req.query.sort === "string" &&
      ["asc", "desc"].includes(req.query.sort.toLowerCase())
        ? req.query.sort.toLowerCase()
        : "desc";

    let matchStage: any = { isDeleted: { $ne: true } };
    if (typeParam) {
      if (typeParam === "accelerated_program") {
        matchStage = { type: "accelerated_program" };
      } else if (typeParam === "grants") {
        matchStage = { type: "grants" };
      } else if (typeParam === "internal") {
        matchStage = { type: "internal" };
      } else if (typeParam === "me") {
        matchStage = { user: new mongoose.Types.ObjectId(userId) };
      } else if (typeParam === "applied_to") {
        // get fundings user has applied to
        const applied = await fundingApplication
          .find({ user: userId })
          .populate("funding", "_id");

        const appliedIds = applied.map((a: any) => a.funding._id);

        if (appliedIds.length > 0) {
          matchStage = { _id: { $in: appliedIds } };
        } else {
          // no matches, return empty right away
          return res.status(200).json({
            success: true,
            message: "",
            data: {
              fundings: [],
              page,
              limit,
              total: 0,
              totalPages: 0,
              hasNext: false,
              hasPrev: page > 1,
            },
          });
        }
      }
    }
    // top-level fundingAmount regex filter (string field)
    const fundingAmountQ = readQueryVal(req.query as any, "fundingAmount").trim();
    if (fundingAmountQ) {
      matchStage.fundingAmount = makeLikeRegex(fundingAmountQ);
    }
    const CUSTOM_FIELD_KEYS: Record<string, string[]> = {
      fundingType: ["Funding type", "Funding Type", "Accelerator"],
      stage: ["Stage", "Target company stage"],
      duration: ["Duration", "Program duration", "Program Duration"],
      typeOfSupport: ["Type of support", "Description / support provided"],
      location: ["Location"],
      investorType: ["Investor type", "Investor Type", "Investing", "investing", "Investing Body", "investing body"],
      therapeuticFocus: ["Therapeutic focus", "Sector / therapeutic focus"],
    };
    
    const customFieldAll: any[] = [];
    for (const [qp, keyOptions] of Object.entries(CUSTOM_FIELD_KEYS)) {
      const raw = readQueryVal(req.query as any, qp);
      const val = raw.trim();
      if (!val) continue;
    
      let valueRegex: RegExp;
      if (qp === "duration") valueRegex = makeDurationRegex(val);
      else if (qp === "location") valueRegex = makeLikeRegex(val, { keep2LetterCaps: true });
      else if (qp === "stage") valueRegex = makeLikeRegex(val, { keepStageLetters: true });
      else valueRegex = makeLikeRegex(val);
    
      const keyRegexes = keyOptions.map(k => new RegExp(`^(?:\uFEFF)?${escapeRegex(k)}$`, "i"));
      customFieldAll.push({
        $elemMatch: {
          key: { $in: keyRegexes },
          value: valueRegex,
        },
      });
    }
    
    if (customFieldAll.length) {
      matchStage.customFields = { $all: customFieldAll };
    }
    // console.log("req.query =", req.query);
    // console.log("duration(raw) =", readQueryVal(req.query as any, "duration"));
    // console.log("customFieldAll =", JSON.stringify(customFieldAll, null, 2));
        
    // console.log(customFieldAll, "customm");
    
    
    if (customFieldAll.length) {
      matchStage.customFields = { $all: customFieldAll }; // AND across fields
    }
    

    // build pipeline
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
            { $unwind: { path: "$user", preserveNullAndEmptyArrays: true } },
            {
              $lookup: {
                from: "fundingapplications",
                let: { fundingId: "$_id" },
                pipeline: [
                  {
                    $match: {
                      $expr: {
                        $and: [
                          { $eq: ["$funding", "$$fundingId"] },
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
              },
            },
          ],
          totalCount: [{ $count: "count" }],
        },
      }
    );

    const result = await Funding.aggregate(pipeline).exec();
    const items = result?.[0]?.items ?? [];
    const total = result?.[0]?.totalCount?.[0]?.count ?? 0;

    return res.status(200).json({
      success: true,
      message: "",
      data: {
        fundings: items,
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
      message: "Error fetching fundings",
      error,
    });
  }
};



export const deleteFunding = async (req: any, res: Response, next: NextFunction) => {
  try {
    const { id } = req.params;
    const userId = req.user?.userId;
    if (!userId || !Types.ObjectId.isValid(userId)) {
      return res.status(401).json({ success: false, message: "Unauthorized-Please log in to continue." });
    }

    const funding = await Funding.findOne({ _id: id, isDeleted: { $ne: true } });
    if (!funding) {
      return res.status(404).json({ success: false, message: "Funding Not Found-The funding doesn't exist." });
    }
    if (funding.user.toString() !== userId) {
      return res.status(403).json({ success: false, message: "Forbidden-You don't have permission to delete this funding." });
    }

    await Funding.findByIdAndUpdate(id, { isDeleted: true });

    res.status(200).json({success:true, message: "Funding Deleted-Your entry has been removed." });
  } catch (error) {
    res.status(500).json({ success: false, message: 'Deletion Failed-Unable to delete this funding entry, try again.', error });
  }
}