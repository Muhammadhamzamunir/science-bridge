import dotenv from 'dotenv';
import path from 'path';

dotenv.config({ path: path.resolve(__dirname, '../../../../.env') });

export type TierCode = 'TR-01' | 'TR-02' | 'TR-03';

export interface ModuleLimitConfig {
  maxFolders: number | null;
  maxFiles: number | null;
}

export interface TierUsageLimits {
  equitable: ModuleLimitConfig;
  licensify: ModuleLimitConfig;
}

export interface TierDefinition {
  code: TierCode;
  label: string;
  description: string;
  amountMonthly: number | null; // USD
  currency: string;
  stripePriceId?: string | null;
  isPaid: boolean;
  usageLimits: TierUsageLimits;
}

const UNLIMITED_LIMITS: ModuleLimitConfig = {
  maxFolders: null,
  maxFiles: null
};

const FREE_LIMITS: ModuleLimitConfig = {
  maxFolders: 5,
  maxFiles: 10
};

const STRIPE_PRICE_TR02 = process.env.STRIPE_PRICE_TR02 || process.env.STRIPE_PRICE_MONTHLY;

export const SUBSCRIPTION_CATALOG: Record<TierCode, TierDefinition> = {
  'TR-01': {
    code: 'TR-01',
    label: 'Free',
    description: 'Explore ScienceBridge with limited workspace capacity.',
    amountMonthly: 0,
    currency: 'usd',
    isPaid: false,
    usageLimits: {
      equitable: { ...FREE_LIMITS },
      licensify: { ...FREE_LIMITS }
    }
  },
  'TR-02': {
    code: 'TR-02',
    label: 'Growth',
    description: 'Full collaboration workspace with billing through Stripe.',
    amountMonthly: 10,
    currency: 'usd',
    stripePriceId: STRIPE_PRICE_TR02,
    isPaid: true,
    usageLimits: {
      equitable: { ...UNLIMITED_LIMITS },
      licensify: { ...UNLIMITED_LIMITS }
    }
  },
  'TR-03': {
    code: 'TR-03',
    label: 'Enterprise',
    description: 'Custom deployment managed by the ScienceBridge team.',
    amountMonthly: null,
    currency: 'usd',
    isPaid: true,
    usageLimits: {
      equitable: { ...UNLIMITED_LIMITS },
      licensify: { ...UNLIMITED_LIMITS }
    }
  }
};

export const DEFAULT_TIER: TierCode = 'TR-01';

export const getTierDefinition = (tier: TierCode): TierDefinition => {
  return SUBSCRIPTION_CATALOG[tier];
};

export const getUsageLimits = (tier: TierCode, overrides?: Partial<TierUsageLimits>): TierUsageLimits => {
  const base = SUBSCRIPTION_CATALOG[tier]?.usageLimits;
  if (!base) {
    return SUBSCRIPTION_CATALOG['TR-01'].usageLimits;
  }

  if (!overrides) {
    return base;
  }

  return {
    equitable: {
      maxFolders: overrides.equitable?.maxFolders ?? base.equitable.maxFolders,
      maxFiles: overrides.equitable?.maxFiles ?? base.equitable.maxFiles
    },
    licensify: {
      maxFolders: overrides.licensify?.maxFolders ?? base.licensify.maxFolders,
      maxFiles: overrides.licensify?.maxFiles ?? base.licensify.maxFiles
    }
  };
};
