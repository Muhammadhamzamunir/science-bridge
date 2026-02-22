import { Document, Schema, Types, model } from 'mongoose';
import { TierCode, TierUsageLimits, DEFAULT_TIER } from '../config/subscriptionTiers';

export enum SubscriptionStatus {
  TRIALING = 'trialing',
  ACTIVE = 'active',
  PAST_DUE = 'past_due',
  CANCELED = 'canceled',
  INCOMPLETE = 'incomplete',
  INCOMPLETE_EXPIRED = 'incomplete_expired',
  UNPAID = 'unpaid'
}

export interface ISubscription extends Document {
  userId: Types.ObjectId;
  tier: TierCode;
  status: SubscriptionStatus;
  stripeCustomerId?: string | null;
  stripeSubscriptionId?: string | null;
  currentPeriodStart?: Date | null;
  currentPeriodEnd?: Date | null;
  cancelAt?: Date | null;
  cancelAtPeriodEnd?: boolean;
  latestInvoiceId?: string;
  metadata?: Record<string, any>;
  usageOverrides?: Partial<TierUsageLimits>;
  createdAt: Date;
  updatedAt: Date;
}

const subscriptionSchema = new Schema<ISubscription>(
  {
    userId: {
      type: Schema.Types.ObjectId,
      ref: 'User',
      required: true,
      unique: true,
      index: true
    },
    tier: {
      type: String,
      required: true,
      default: DEFAULT_TIER
    },
    status: {
      type: String,
      enum: Object.values(SubscriptionStatus),
      default: SubscriptionStatus.INCOMPLETE
    },
    stripeCustomerId: {
      type: String,
      index: true
    },
    stripeSubscriptionId: {
      type: String,
      index: true
    },
    currentPeriodStart: Date,
    currentPeriodEnd: Date,
    cancelAt: Date,
    cancelAtPeriodEnd: Boolean,
    latestInvoiceId: String,
    metadata: {
      type: Schema.Types.Mixed,
      default: {}
    },
    usageOverrides: {
      type: Schema.Types.Mixed,
      default: null
    }
  },
  {
    timestamps: true
  }
);

subscriptionSchema.index({ stripeSubscriptionId: 1 });
subscriptionSchema.index({ status: 1 });

export const Subscription = model<ISubscription>('Subscription', subscriptionSchema);
