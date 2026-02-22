import {model,Document, Types} from "mongoose"
import {networkSchema} from "../schemas/networkSchema"

interface IFollower {
    userId: Types.ObjectId;
    createdAt: Date;
  }
  
  export interface INetwork extends Document {
    author: Types.ObjectId;
    followers: IFollower[];
    following: IFollower[];
    createdAt: Date;
    updatedAt: Date;
  }
  export const Network = model<INetwork>('Network', networkSchema);