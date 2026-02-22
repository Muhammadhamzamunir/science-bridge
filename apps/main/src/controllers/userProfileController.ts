import { Request, Response, NextFunction } from "express";
import { UserProfile } from "../models/userProfileModel";
import { User } from "../models/userModel";
import { getUserOpportunityApplications } from "./opportunityApplicationController";
import { UserFeed } from "../models/userFeedModel";
import { Network } from "../models/networkModel";
import mongoose, { Types } from "mongoose";
import {IPTechnology} from "../schemas/ipTechnologies";
import { ClaimedIPTechnology } from "../models/claimedIPTechnologiesModel";
import { S3Service, uploadRemoteImageToS3 } from "../utils/s3";

const allowedTypes = ["experience", "publications", "education"] as const;
type ProfileArrayKeys = typeof allowedTypes[number];

const getOrCreateProfile = async (userId: string) => {
  let profile = await UserProfile.findOne({ user: userId });
  if (!profile) {
      profile = new UserProfile({
        user: userId,
        headline: "",
        about: "",
        profilePicture: "",
        coverPicture: "",
        publications: [],
        education: [],
        experience: [],
        ipTechnologies: [],
      });
      await profile.save();
  }
  return profile;
};

export const getUserProfile = async (req: any, res: Response) => {
  try {
    const userId = req.user?.userId;
    if (!userId) return res.status(400).json({ message: "User ID required" });

    const profile = await getOrCreateProfile(userId);
    const user = await User.findById(userId).select("email name location headline");
    const ipTechnologies = await IPTechnology.find({
      "details.licensing_contacts.email": user?.email
    });
    profile.ipTechnologies = ipTechnologies.map(ip => ip._id) as Types.ObjectId[];
    await profile.save();

    const populatedProfile = await UserProfile.findOne({ user: userId })
      .populate('ipTechnologies');
    
    // Filter out deleted publications
    if (populatedProfile && populatedProfile.publications) {
      populatedProfile.publications = populatedProfile.publications.filter(
        (pub: any) => !pub.isDeleted
      );
    }
    
    return res.json({
      success: true,
      message:'',
      profile: populatedProfile
    });
  } catch (error) {
    return res.status(500).json({ message: "Server error", error });
  }
};

export const getOtherUserProfile = async (req: any, res: Response) => {
  console.log("[getOtherUserProfile] Request received");
  console.log("Headers:", req.headers);
  console.log("Body:", req.body);
  console.log("Query:", req.query);
  try {
    const userId = req.params?.id;
    if (!userId) return res.status(400).json({ message: "User ID required" });

    let profile = await UserProfile.findOne({ user: userId }).populate("user","email name location");

    if (!profile) {
      profile = new UserProfile({
        user: userId,
        headline: "",
        about: "",
        location: null,
        profilePicture: "",
        coverPicture: "",
        publications: [],
        education: [],
        experience: [],
      });
      await profile.save();
    }
    
    // Filter out deleted publications
    if (profile && profile.publications) {
      profile.publications = profile.publications.filter(
        (pub: any) => !pub.isDeleted
      );
    }
    const query: any = { author: userId };
    const feeds = await UserFeed.find(query)
        .sort({ createdAt: -1 })
        .populate("author", "name email role avatar")
      
    const result = await Network.aggregate([
  { $match: { author: new mongoose.Types.ObjectId(userId) } },
  { $project: { _id: 0, followerCount: { $size: "$followers" } } }
]);

const followers = result[0]?.followerCount || 0;

    const claimedIPs = await ClaimedIPTechnology.find({
      userId: userId,
      isVerified: true
    })
    .populate('IP_id')
    .sort({ updatedAt: -1 });

    return res.json({
      success: true,
      message:'',
      data:{
        profile,
        feeds,
        followers,
        claimedIPs: claimedIPs.map(claim => ({
          id: claim._id,
          claimedAt: claim.updatedAt,
          ipTechnology: claim.IP_id
        }))
      }
    });
  } catch (error) {
    return res.status(500).json({ message: "Server error", error });
  }
};



export const updateGeneralInfo = async (req: any, res: Response) => {
  try {
    const userId = req.user?.userId;
    const { headline, location, about } = req.body;

    const profile = await UserProfile.findOne({ user: userId });
    const user = await User.findById(userId);
    if (!profile || !user) return res.status(404).json({ message: "Profile not found" });

    if (headline !== undefined) {
      profile.headline = headline;
      user.headline = headline;
    }
    if (about !== undefined) profile.about = about;
    
    if (req.file) {
      const result = await S3Service.uploadFile(req.file, 'public', 'profiles');
      const fileUrl = result.url;
      const s3Key = result.key;
      profile.profilePicture = fileUrl;
      profile.profilePictureKey = s3Key;
      user.avatar = fileUrl;
    }

    await profile.save();
    await user.save();
    
    // Filter out deleted publications before returning
    if (profile && profile.publications) {
      profile.publications = profile.publications.filter(
        (pub: any) => !pub.isDeleted
      );
    }
    
    return res.json(profile);
  } catch (error) {
    return res.status(500).json({ message: "Server error", error });
  }
};

// -------- UPDATE COVER PICTURE --------
export const updateCoverPicture = async (req: any, res: Response) => {
  try {
    const userId = req.user?.userId;
    if (!req.file) return res.status(400).json({ message: "No file uploaded" });

    const profile = await UserProfile.findOne({ user: userId });
    if (!profile) return res.status(404).json({ message: "Profile not found" });

    const result = await S3Service.uploadFile(req.file, 'public', 'profiles');
    profile.coverPicture = result.url;
    profile.coverPictureKey = result.key;
    await profile.save();

    // Filter out deleted publications before returning
    if (profile && profile.publications) {
      profile.publications = profile.publications.filter(
        (pub: any) => !pub.isDeleted
      );
    }

    return res.json(profile);
  } catch (error) {
    return res.status(500).json({ message: "Server error", error });
  }
};

// -------- ADD ITEM (Experience/Publication/Education) --------
export const addItem = async (req: any, res: Response) => {
  try {
    const { type } = req.params;
    const userId = req.user?.userId;

    if (!allowedTypes.includes(type)) {
      return res.status(400).json({ message: "Invalid type" });
    }

    const profile = await UserProfile.findOne({ user: userId });
    if (!profile) return res.status(404).json({ message: "Profile not found" });

    let logo = null;
    let logoKey = null;
    if(req.file){
      const result = await S3Service.uploadFile(req.file, 'public', 'profiles');
      logo = result.url;
      logoKey = result.key;
    }
    const newItem = {
      ...req.body,
      logo: logo,
      logoKey: logoKey
    };

    (profile[type as ProfileArrayKeys] as Array<any>).push(newItem);
    await profile.save();

    // Filter out deleted publications before returning
    if (profile && profile.publications) {
      profile.publications = profile.publications.filter(
        (pub: any) => !pub.isDeleted
      );
    }

    return res.json(profile);
  } catch (error) {
    return res.status(500).json({ message: "Server error", error });
  }
};



export const editItem = async (req: any, res: Response) => {
  try {
    const { type, itemId } = req.params; // type: "experience" | "publication" | "education"
    const userId = req.user?.userId;

    if (!allowedTypes.includes(type)) {
      return res.status(400).json({ message: "Invalid type" });
    }

    const profile = await UserProfile.findOne({ user: userId });
    if (!profile) return res.status(404).json({ message: "Profile not found" });

    const items = profile[type as ProfileArrayKeys] as Array<any>;
    const itemIndex = items.findIndex((item: any) => String(item.id) === String(itemId));
    if (itemIndex === -1) return res.status(404).json({ message: "Item not found" });
    const updatedFields: any = {
      ...req.body,
    };

    if (req.file) {
      const result = await S3Service.uploadFile(req.file, 'public', 'profiles');
      updatedFields.logo = result.url;
      updatedFields.logoKey = result.key;
    }

    items[itemIndex] = {
      ...items[itemIndex]._doc,
      ...updatedFields,
    };

    profile[type as ProfileArrayKeys] = items;
    await profile.save();

    // Filter out deleted publications before returning
    if (profile && profile.publications) {
      profile.publications = profile.publications.filter(
        (pub: any) => !pub.isDeleted
      );
    }

    return res.json(profile);
  } catch (error) {
    console.error("Error in editItem:", error);
    return res.status(500).json({ message: "Server error", error });
  }
};


export const deleteItem = async (req: any, res: Response) => {
  try {
    const { type, itemId } = req.params;
    const userId = req.user?.userId;

    if (!allowedTypes.includes(type)) {
      return res.status(400).json({ message: "Invalid type" });
    }

    const profile = await UserProfile.findOne({ user: userId });
    if (!profile) return res.status(404).json({ message: "Profile not found" });

    profile[type as ProfileArrayKeys] = (profile[type as ProfileArrayKeys] as Array<any>).filter((item: any) => item.id !== itemId);
    await profile.save();

    // Filter out deleted publications before returning
    if (profile && profile.publications) {
      profile.publications = profile.publications.filter(
        (pub: any) => !pub.isDeleted
      );
    }

    return res.json(profile);
  } catch (error) {
    return res.status(500).json({ message: "Server error", error });
  }
};


export const updatePreferences = async (req: any, res: Response) => {
  try {
    const { preferences } = req.body;
     const userId = req.user?.userId;
    if (!Array.isArray(preferences)) {
      return res.status(400).json({
        success: false,
        message: "preferences must be an array of strings",
      });
    }
    const clean: string[] = preferences
    .map((s: string) => s.trim())
    .filter(Boolean);
    const updated = await User.findOneAndUpdate(
      { _id: userId },
      { $set: { preferences: clean } }, 
      { new: true, runValidators: true }
    ).select("-password");

    if (!updated) {
      return res.status(404).json({ success: false, message: "User not found" });
    }

    return res.status(200).json({
      success: true,
      message: "Preferences saved",
      data: { user: updated },
    });
  } catch (err: any) {
    console.error("upsertPreferences error:", err);
    return res.status(500).json({
      success: false,
      message: err.message || "Failed to save preferences",
    });
  }
};



export const getPreference = async (req: any, res: Response) => {
  try {
     const userId = req.user?.userId;
   const user = await User.findById(userId).select("preferences");

    if (!user) {
      return res.status(404).json({ success: false, message: "User not found" });
    }

    return res.status(200).json({
      success: true,
      message: "",
      preferences:user.preferences || [],
    });
  } catch (err: any) {
    return res.status(500).json({
      success: false,
      message: err.message || "Failed to get preferences",
    });
  }
};

// -------- PUT (Create or Update) PROFILE --------
export const patchOrCreateProfile = async (req: any, res: Response) => {
  try {
    const userId = req.user?.userId;
    let { experience, publications, education, headline, location, about, profilePicture, profilePictureUrl } = req.body || {};
    
    // Handle multipart form where arrays arrive as JSON strings
    const parseArrayField = (val: any, field: string) => {
      if (Array.isArray(val)) return val;
      if (typeof val === 'string') {
        const trimmed = val.trim();
        if (trimmed.startsWith('[') || trimmed.startsWith('{')) {
          try {
            const parsed = JSON.parse(trimmed);
            if (Array.isArray(parsed)) return parsed;
            console.warn(`[putProfile] Field '${field}' parsed JSON but was not an array`);
            return [];
          } catch (e) {
            console.warn(`[putProfile] Failed to parse field '${field}' as JSON`, e);
            return [];
          }
        }
      }
      return [];
    };

    experience = parseArrayField(experience, 'experience');
    publications = parseArrayField(publications, 'publications');
    education = parseArrayField(education, 'education');

  const profile = await getOrCreateProfile(userId);
  const user = await User.findById(userId).select('avatar headline');
    if (!profile) return res.status(404).json({ message: "Profile not found" });
    const filesByField: Record<string, Express.Multer.File> = {};
    (req.files || []).forEach((f: any) => { filesByField[f.fieldname] = f; });

    const isHttpUrl = (v: any) => typeof v === 'string' && /^https?:/i.test(v.trim());

    const isOurHostedUrl = (url: string) =>
  /^https:\/\/sciencebridge-public\.s3\.[a-z0-9-]+\.amazonaws\.com\//i.test(url.trim());

    
  const processArray = async (
  group: 'experience'|'publications'|'education',
  incoming: any[],
  existing: any[]
) => {
  if (!Array.isArray(incoming)) return existing; // ignore malformed input

  const byId = new Map(existing.filter((i: any) => i.id).map((i: any) => [String(i.id), i]));

  return Promise.all(
    incoming.map(async (item: any, idx: number) => {
      const prev = item.id ? byId.get(String(item.id)) : undefined;
      const merged: any = { ...(prev ? (prev._doc || prev) : {}), ...item };

      const fileKey = `${group}_logo_${item.id ? item.id : 'new_' + idx}`;
      const fileObj = filesByField[fileKey];

      // Explicit delete
      if (item.logo === '') {
        merged.logo = '';
        merged.logoKey = '';
        return merged;
      }

      // Multipart upload (fileObj)
      if (fileObj) {
        const result = await S3Service.uploadFile(fileObj, 'public', 'profiles');
        merged.logo = result.url;
        merged.logoKey = result.key;
        return merged;
      }

      // Remote URL (LinkedIn)
      const remoteUrl =
        typeof item.logo === 'string' && item.logo
          ? item.logo
          : typeof item.logoUrl === 'string'
          ? item.logoUrl
          : null;

      if (remoteUrl && isHttpUrl(remoteUrl)) {
        const trimmed = remoteUrl.trim();

        // Skip re-upload if already our hosted S3 url
        if (!isOurHostedUrl(trimmed)) {
          const uploaded = await uploadRemoteImageToS3(trimmed, 'public', 'profiles');
          if (uploaded) {
            merged.logo = uploaded.url;
            merged.logoKey = uploaded.key;
            return merged;
          }
        }

        // fallback / already hosted
        merged.logo = trimmed;
      }

      return merged;
    })
  );
};


  profile.experience = await processArray('experience', experience, profile.experience);
  profile.publications = await processArray('publications', publications, profile.publications);
  profile.education = await processArray('education', education, profile.education);

    if (headline !== undefined) profile.headline = headline;
    if (location !== undefined) profile.location = location;
    if (about !== undefined) profile.about = about;
    const singleProfilePicFile = (req.files || []).find((f: any) => f.fieldname === 'profilePicture');
    if (profilePicture === '') {
      profile.profilePicture = '';
      if (user) user.avatar = '';

      /* if the profile picture is a file */
    } else if (singleProfilePicFile) {
      const result = await S3Service.uploadFile(singleProfilePicFile, 'public', 'profiles');
      if(!result) return res.json({ success: false, message: "Failed to upload profile picture" });
      profile.profilePicture = result.url;
      profile.profilePictureKey = result.key;
      if (user) user.avatar = result.url;

      /* if the profile picture is a URL */
    } else if (profilePicture && /^https?:/i.test(profilePicture)) {
  const val = profilePicture.trim();

  if (!isOurHostedUrl(val)) {
    const result = await uploadRemoteImageToS3(val, 'public', 'profiles');
    if (result) {
      profile.profilePicture = result.url;
      profile.profilePictureKey = result.key;
      if (user) user.avatar = result.url;
    } else {
      // fallback (optional)
      profile.profilePicture = val;
      if (user) user.avatar = val;
    }
  } else {
    // already hosted by us
    profile.profilePicture = val;
    if (user) user.avatar = val;
  }

} else if (profilePictureUrl && /^https?:/i.test(profilePictureUrl)) {
  const incoming = profilePictureUrl.trim();

  if (!isOurHostedUrl(incoming)) {
    const result = await uploadRemoteImageToS3(incoming, 'public', 'profiles');
    if (result) {
      profile.profilePicture = result.url;
      profile.profilePictureKey = result.key;
      if (user) user.avatar = result.url;
    } else {
      profile.profilePicture = incoming;
      if (user) user.avatar = incoming;
    }
  } else {
    profile.profilePicture = incoming;
    if (user) user.avatar = incoming;
  }
}

    await profile.save();
    if (user) await user.save();
    
    // Filter out deleted publications before returning
    if (profile && profile.publications) {
      profile.publications = profile.publications.filter(
        (pub: any) => !pub.isDeleted
      );
    }
    
    return res.json({ success: true, message: "Profile updated", profile });
  } catch (error: any) {
    console.error('putProfile error:', error);
    return res.status(500).json({ message: "Server error", error: error.message });
  }
};
