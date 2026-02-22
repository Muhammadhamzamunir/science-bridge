import { model, Document, Types } from "mongoose";
import { claimedIPTechnologiesSchema, IClaimedIPTechnology } from "../schemas/claimedIPTechnologiesSchema";

export { IClaimedIPTechnology };
export const ClaimedIPTechnology = model<IClaimedIPTechnology>("ClaimedIPTechnology", claimedIPTechnologiesSchema);
