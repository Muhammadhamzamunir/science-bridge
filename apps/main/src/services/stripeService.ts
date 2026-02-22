import Stripe from 'stripe';
import dotenv from 'dotenv';
import path from 'path';
import { TierCode, SUBSCRIPTION_CATALOG } from '../config/subscriptionTiers';

dotenv.config({ path: path.resolve(__dirname, '../../../../.env') });

const STRIPE_SECRET_KEY = process.env.STRIPE_SECRET_KEY;
const STRIPE_WEBHOOK_SECRET = process.env.STRIPE_WEBHOOK_SECRET;

if (!STRIPE_SECRET_KEY) {
  throw new Error('Missing environment variable: STRIPE_SECRET_KEY');
}

const APP_URL = process.env.APP_URL || process.env.BASE_URL || 'http://localhost:5173';
const DEFAULT_SUCCESS_URL = process.env.STRIPE_CHECKOUT_SUCCESS_URL || `${APP_URL}`;
const DEFAULT_CANCEL_URL = process.env.STRIPE_CHECKOUT_CANCEL_URL || `${APP_URL}`;

export const stripe = new Stripe(STRIPE_SECRET_KEY, {
  apiVersion: '2025-10-29.clover'
});

export const getAvailableTiers = () => Object.values(SUBSCRIPTION_CATALOG);

type CheckoutSessionParams = {
  userId: string;
  email: string;
  name?: string | null;
  tier: TierCode;
  successUrl?: string;
  cancelUrl?: string;
};

const requireStripePriceId = (tier: TierCode) => {
  const definition = SUBSCRIPTION_CATALOG[tier];
  if (!definition || !definition.stripePriceId) {
    throw new Error(`No Stripe price configured for tier ${tier}`);
  }
  return definition.stripePriceId;
};

export const ensureStripeCustomer = async (userId: string, email: string, name?: string | null) => {
  const query = `metadata['userId']:'${userId}'`;
  const existing = await stripe.customers.search({ query, limit: 1 }).catch(() => ({ data: [] }));
  if (existing?.data?.length) {
    const customer = existing.data[0];
    const updates: Stripe.CustomerUpdateParams = {};
    if (!customer.email && email) {
      updates.email = email;
    }
    if (!customer.name && name) {
      updates.name = name;
    }
    if (Object.keys(updates).length) {
      await stripe.customers.update(customer.id, updates);
    }
    return customer;
  }

  return stripe.customers.create({
    email,
    name: name ?? undefined,
    metadata: {
      userId
    }
  });
};

export const createCheckoutSessionForTier = async (params: CheckoutSessionParams) => {
  const priceId = requireStripePriceId(params.tier);
  const customer = await ensureStripeCustomer(params.userId, params.email, params.name);

  const successUrl = params.successUrl || DEFAULT_SUCCESS_URL;
  const cancelUrl = params.cancelUrl || DEFAULT_CANCEL_URL;

  const session = await stripe.checkout.sessions.create({
    mode: 'subscription',
    customer: customer.id,
    success_url: successUrl,
    cancel_url: cancelUrl,
    allow_promotion_codes: true,
    automatic_tax: { enabled: false },
    line_items: [
      {
        price: priceId,
        quantity: 1
      }
    ],
    subscription_data: {
      metadata: {
        userId: params.userId,
        tierCode: params.tier
      }
    },
    metadata: {
      userId: params.userId,
      tierCode: params.tier
    }
  });

  return { session, customerId: customer.id };
};

export const verifyWebhookSignature = (payload: Buffer, signature: string) => {
  if (!STRIPE_WEBHOOK_SECRET) {
    throw new Error('Missing STRIPE_WEBHOOK_SECRET for webhook verification');
  }
  return stripe.webhooks.constructEvent(payload, signature, STRIPE_WEBHOOK_SECRET);
};

export const retrieveStripeSubscription = async (subscriptionId: string) => {
  return stripe.subscriptions.retrieve(subscriptionId, {
    expand: ['latest_invoice.payment_intent']
  });
};

export const cancelStripeSubscription = async (subscriptionId: string, cancelAtPeriodEnd = true) => {
  if (cancelAtPeriodEnd) {
    return stripe.subscriptions.update(subscriptionId, {
      cancel_at_period_end: true
    });
  }
  return stripe.subscriptions.cancel(subscriptionId);
};
export const resumeStripeSubscription = async (subscriptionId: string) => {
  return stripe.subscriptions.update(subscriptionId, {
    cancel_at_period_end: false,
  });
};
