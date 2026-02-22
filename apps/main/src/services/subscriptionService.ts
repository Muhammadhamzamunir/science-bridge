import { Types } from 'mongoose';
import Stripe from 'stripe';
import { Subscription as SubscriptionModel, SubscriptionStatus, ISubscription } from '../models/subscription';
import { TierCode, SUBSCRIPTION_CATALOG, getUsageLimits, TierUsageLimits, DEFAULT_TIER, getTierDefinition } from '../config/subscriptionTiers';
import { User } from '../models/userModel';
import EquitableFolder from '../models/equitableFolder';
import Equitable from '../models/equitable';
import LicensifyFolder from '../models/licensifyFolder';
import Licensify from '../models/licensify';

export interface UsageSnapshot {
  equitable: {
    folders: number;
    files: number;
  };
  licensify: {
    folders: number;
    files: number;
  };
}

export interface SubscriptionSummary {
  tier: TierCode;
  tierLabel: string;
  description: string;
  amountMonthly: number | null;
  currency: string;
  status: SubscriptionStatus;
  isPaidTier: boolean;
  currentPeriodStart: Date | null;
  currentPeriodEnd: Date | null;
  cancelAt: Date | null;
  cancelAtPeriodEnd: boolean;
  stripeCustomerId?: string | null;
  stripeSubscriptionId?: string | null;
  usageLimits: TierUsageLimits;
  usage: UsageSnapshot;
}

type StripeSubscriptionWithLegacyPeriods = Stripe.Subscription & {
  current_period_start?: number | null;
  current_period_end?: number | null;
};

const extractPeriodBounds = (subscription: Stripe.Subscription) => {
  const legacy = subscription as StripeSubscriptionWithLegacyPeriods;
  const primaryItem = subscription.items?.data?.[0];
  const startUnix = legacy.current_period_start ?? primaryItem?.current_period_start ?? null;
  const endUnix = legacy.current_period_end ?? primaryItem?.current_period_end ?? null;
  return {
    start: startUnix ? new Date(startUnix * 1000) : undefined,
    end: endUnix ? new Date(endUnix * 1000) : undefined
  };
};
const ACTIVE_STATUSES = new Set<SubscriptionStatus>([
  SubscriptionStatus.ACTIVE,
  SubscriptionStatus.TRIALING,
  SubscriptionStatus.PAST_DUE
]);

export const isActiveSubscriptionStatus = (status?: SubscriptionStatus | null): boolean => {
  if (!status) {
    return false;
  }
  return ACTIVE_STATUSES.has(status);
};

const mapStripeStatus = (status: Stripe.Subscription.Status): SubscriptionStatus => {
  switch (status) {
    case 'trialing':
      return SubscriptionStatus.TRIALING;
    case 'active':
      return SubscriptionStatus.ACTIVE;
    case 'past_due':
      return SubscriptionStatus.PAST_DUE;
    case 'canceled':
      return SubscriptionStatus.CANCELED;
    case 'incomplete':
      return SubscriptionStatus.INCOMPLETE;
    case 'incomplete_expired':
      return SubscriptionStatus.INCOMPLETE_EXPIRED;
    case 'unpaid':
      return SubscriptionStatus.UNPAID;
    default:
      return SubscriptionStatus.INCOMPLETE;
  }
};

export const fetchUsageSnapshot = async (userId: string): Promise<UsageSnapshot> => {
  const objectId = new Types.ObjectId(userId);

  const [equitableFolders, equitableFiles, licensifyFolders, licensifyFiles] = await Promise.all([
    EquitableFolder.countDocuments({ createdBy: objectId }),
    Equitable.countDocuments({ uploadedBy: objectId, isLatest: true }),
    LicensifyFolder.countDocuments({ createdBy: objectId }),
    Licensify.countDocuments({ uploadedBy: objectId, isLatest: true })
  ]);

  return {
    equitable: {
      folders: equitableFolders,
      files: equitableFiles
    },
    licensify: {
      folders: licensifyFolders,
      files: licensifyFiles
    }
  };
};

export const getSubscriptionForUser = async (userId: string): Promise<ISubscription | null> => {
  return SubscriptionModel.findOne({ userId });
};

export const determineEffectiveTier = (userTier: string | undefined | null, subscription?: ISubscription | null): TierCode => {
  if (subscription && ACTIVE_STATUSES.has(subscription.status)) {
    return subscription.tier;
  }
  if (userTier && (SUBSCRIPTION_CATALOG as any)[userTier]) {
    return userTier as TierCode;
  }
  return DEFAULT_TIER;
};

export const syncUserTierFromSubscription = async (userId: string, subscription?: ISubscription | null) => {
  const user = await User.findById(userId);
  if (!user) {
    return;
  }
  const tier = determineEffectiveTier(user.tier, subscription);
  if (tier !== user.tier) {
    user.tier = tier;
    await user.save();
  }
};

export const upsertSubscriptionFromStripe = async (
  stripeSubscription: Stripe.Subscription
): Promise<ISubscription | null> => {
  const tierCode = (stripeSubscription.metadata?.tierCode as TierCode) || 'TR-02';
  const userIdFromMetadata = stripeSubscription.metadata?.userId;
  const customerId = typeof stripeSubscription.customer === 'string'
    ? stripeSubscription.customer
    : stripeSubscription.customer?.id;

  let query: any = {};
  if (userIdFromMetadata) {
    query.userId = userIdFromMetadata;
  } else {
    query = { stripeSubscriptionId: stripeSubscription.id };
  }

  const periodBounds = extractPeriodBounds(stripeSubscription);

  const updatePayload = {
    tier: tierCode,
    status: mapStripeStatus(stripeSubscription.status),
    stripeCustomerId: customerId,
    stripeSubscriptionId: stripeSubscription.id,
    currentPeriodStart: periodBounds.start,
    currentPeriodEnd: periodBounds.end,
    cancelAt: stripeSubscription.cancel_at
      ? new Date(stripeSubscription.cancel_at * 1000)
      : null,
    cancelAtPeriodEnd: stripeSubscription.cancel_at_period_end ?? false,
    latestInvoiceId: typeof stripeSubscription.latest_invoice === 'string'
      ? stripeSubscription.latest_invoice
      : stripeSubscription.latest_invoice?.id,
    metadata: stripeSubscription.metadata
  };

  const subscription = await SubscriptionModel.findOneAndUpdate(
    query,
    updatePayload,
    {
      new: true,
      upsert: true,
      setDefaultsOnInsert: true
    }
  );

  if (subscription) {
    await syncUserTierFromSubscription(subscription.userId.toString(), subscription);
  }

  return subscription;
};

export const createOrUpdateLocalSubscription = async (
  userId: string,
  data: Partial<ISubscription>
): Promise<ISubscription> => {
  const subscription = await SubscriptionModel.findOneAndUpdate(
    { userId },
    data,
    {
      new: true,
      upsert: true,
      setDefaultsOnInsert: true
    }
  );
  await syncUserTierFromSubscription(userId, subscription);
  return subscription;
};

export const getSubscriptionSummary = async (userId: string): Promise<SubscriptionSummary> => {
  const user = await User.findById(userId).select('tier');
  if (!user) {
    throw new Error('User not found');
  }

  const [subscription, usage] = await Promise.all([
    getSubscriptionForUser(userId),
    fetchUsageSnapshot(userId)
  ]);

  const effectiveTier = determineEffectiveTier(user.tier, subscription);
  const tierDefinition = getTierDefinition(effectiveTier);
  const usageLimits = getUsageLimits(effectiveTier, subscription?.usageOverrides ?? undefined);

  return {
    tier: effectiveTier,
    tierLabel: tierDefinition.label,
    description: tierDefinition.description,
    amountMonthly: tierDefinition.amountMonthly,
    currency: tierDefinition.currency,
    status: subscription?.status || (!tierDefinition.isPaid ? SubscriptionStatus.ACTIVE : SubscriptionStatus.CANCELED),
    isPaidTier: tierDefinition.isPaid,
    currentPeriodStart: subscription?.currentPeriodStart || null,
    currentPeriodEnd: subscription?.currentPeriodEnd || null,
    cancelAt: subscription?.cancelAt || null,
    cancelAtPeriodEnd: subscription?.cancelAtPeriodEnd ?? false,
    stripeCustomerId: subscription?.stripeCustomerId || null,
    stripeSubscriptionId: subscription?.stripeSubscriptionId || null,
    usageLimits,
    usage
  };
};

export const ensureUserTier = async (userId: string, tier: TierCode) => {
  await User.findByIdAndUpdate(userId, { tier });
};

export const hasReachedLimit = (
  usage: UsageSnapshot,
  limits: any,
  feature: keyof UsageSnapshot,
  resource: keyof UsageSnapshot['equitable']
): boolean => {
  const max = limits[feature][resource as 'folders' | 'files'];
  if (max === null || max === undefined) {
    return false;
  }
  return usage[feature][resource as 'folders' | 'files'] >= max;
};

export const getAdminSubscriptionList = async () => {
  return SubscriptionModel.find()
    .populate('userId', 'name email tier role')
    .sort({ updatedAt: -1 });
};










