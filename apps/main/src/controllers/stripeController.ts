import { Request, Response } from 'express';
import Stripe from 'stripe';
import { SUBSCRIPTION_CATALOG, TierCode } from '../config/subscriptionTiers';
import {
  createCheckoutSessionForTier,
  getAvailableTiers,
  cancelStripeSubscription,
  resumeStripeSubscription,
  retrieveStripeSubscription,
  verifyWebhookSignature
} from '../services/stripeService';
import {
  getSubscriptionSummary,
  createOrUpdateLocalSubscription,
  getAdminSubscriptionList,
  upsertSubscriptionFromStripe,
  getSubscriptionForUser,
  isActiveSubscriptionStatus,
  ensureUserTier
} from '../services/subscriptionService';
import { SubscriptionStatus,Subscription as SubscriptionModel } from '../models/subscription';
import { User } from '../models/userModel';

const asTierCode = (value?: string): TierCode => {
  if (!value) {
    return 'TR-02';
  }
  return (Object.keys(SUBSCRIPTION_CATALOG) as TierCode[]).includes(value as TierCode)
    ? (value as TierCode)
    : 'TR-02';
};

const toStripeDate = (epochSeconds?: number | null) => {
  if (!epochSeconds) {
    return null;
  }
  return new Date(epochSeconds * 1000).toISOString();
};

type InvoiceWithSubscription = Stripe.Invoice & {
  subscription?: string | Stripe.Subscription | null;
};

const resolveSubscriptionId = (value: string | Stripe.Subscription | null | undefined) => {
  if (!value) {
    return null;
  }
  return typeof value === 'string' ? value : value.id;
};

export const getTiers = (_req: Request, res: Response) => {
  res.json({
    success: true,
    data: {
      tiers: getAvailableTiers()
    }
  });
};

export const getMySubscription = async (req: any, res: Response) => {
  try {
    const userId = req.user?.userId;
    if (!userId) {
      return res.status(401).json({ success: false, error: 'Authentication required' });
    }
    const summary = await getSubscriptionSummary(userId);
    res.json({ success: true, data: summary });
  } catch (error: any) {
    console.error('getMySubscription error', error);
    res.status(500).json({ success: false, error: error.message || 'Unable to load subscription' });
  }
};

export const createSubscriptionCheckout = async (req: any, res: Response) => {
  try {
    const userId = req.user?.userId;
    if (!userId) {
      return res.status(401).json({ success: false, error: 'Authentication required' });
    }

    const tierCode = asTierCode(req.body?.tierCode);
    const tierDefinition = SUBSCRIPTION_CATALOG[tierCode];

    if (!tierDefinition) {
      return res.status(400).json({ success: false, error: 'Invalid tier selection' });
    }

    if (!tierDefinition.isPaid) {
      await createOrUpdateLocalSubscription(userId, {
        tier: tierCode,
        status: SubscriptionStatus.ACTIVE,
        stripeSubscriptionId: null,
        stripeCustomerId: null,
        cancelAt: null,
        cancelAtPeriodEnd: false,
        metadata: { downgradedAt: new Date().toISOString() }
      });
      const summary = await getSubscriptionSummary(userId);
      return res.json({
        success: true,
        data: {
          checkoutRequired: false,
          summary
        }
      });
    }

    const existing = await getSubscriptionForUser(userId);
    if (
      existing &&
      existing.stripeSubscriptionId &&
      isActiveSubscriptionStatus(existing.status) &&
      existing.tier === tierCode
    ) {
      return res.status(409).json({ success: false, error: 'An active subscription already exists.' });
    }

    if (!tierDefinition.stripePriceId) {
      return res.status(400).json({ success: false, error: 'Tier is missing Stripe price configuration' });
    }

    const user = await User.findById(userId).select('email name');
    if (!user || !user.email) {
      return res.status(400).json({ success: false, error: 'User email is required to subscribe' });
    }

    const { successUrl, cancelUrl } = req.body || {};

    const { session, customerId } = await createCheckoutSessionForTier({
      userId,
      tier: tierCode,
      email: user.email,
      name: user.name,
      successUrl,
      cancelUrl
    });

    const expiresAtIso = session.expires_at ? new Date(session.expires_at * 1000).toISOString() : null;
    const metadata: Record<string, any> = {
      checkoutSessionId: session.id
    };
    if (expiresAtIso) {
      metadata.checkoutExpiresAt = expiresAtIso;
    }

    await createOrUpdateLocalSubscription(userId, {
      tier: tierCode,
      status: SubscriptionStatus.INCOMPLETE,
      stripeCustomerId: customerId,
      stripeSubscriptionId: null,
      cancelAt: null,
      cancelAtPeriodEnd: false,
      metadata
    });

    const summary = await getSubscriptionSummary(userId);

    res.json({
      success: true,
      data: {
        checkoutRequired: true,
        checkoutSessionId: session.id,
        checkoutUrl: session.url,
        expiresAt: expiresAtIso,
        summary
      }
    });
  } catch (error: any) {
    console.error('createSubscriptionCheckout error', error);
    res.status(500).json({ success: false, error: error.message || 'Unable to create checkout session' });
  }
};

export const cancelSubscription = async (req: any, res: Response) => {
  try {
    const userId = req.user?.userId;
    if (!userId) {
      return res.status(401).json({ success: false, error: 'Authentication required' });
    }

    const { immediate = false } = req.body || {};
    const subscription = await getSubscriptionForUser(userId);

    if (!subscription || !subscription.stripeSubscriptionId) {
      await createOrUpdateLocalSubscription(userId, {
        tier: 'TR-01',
        status: SubscriptionStatus.CANCELED,
        stripeSubscriptionId: null,
        cancelAt: null,
        cancelAtPeriodEnd: false
      });
      const summary = await getSubscriptionSummary(userId);
      return res.json({ success: true, data: { summary } });
    }

    const updated = await cancelStripeSubscription(subscription.stripeSubscriptionId, !immediate);
    await upsertSubscriptionFromStripe(updated);

    if (immediate) {
      await ensureUserTier(userId, 'TR-01');
    }

    const summary = await getSubscriptionSummary(userId);

    res.json({
      success: true,
      data: {
        subscriptionId: updated.id,
        cancelAt: toStripeDate(updated.cancel_at),
        cancelAtPeriodEnd: updated.cancel_at_period_end,
        summary
      }
    });
  } catch (error: any) {
    console.error('cancelSubscription error', error);
    res.status(500).json({ success: false, error: error.message || 'Unable to cancel subscription' });
  }
};

export const resumeSubscription = async (req: any, res: Response) => {
  try {
    const userId = req.user?.userId;
    if (!userId) {
      return res.status(401).json({ success: false, error: 'Authentication required' });
    }

    const subscription = await getSubscriptionForUser(userId);
    if (!subscription || !subscription.stripeSubscriptionId) {
      return res.status(400).json({ success: false, error: 'No Stripe subscription to resume' });
    }

    const resumed = await resumeStripeSubscription(subscription.stripeSubscriptionId);
    await upsertSubscriptionFromStripe(resumed);
    await ensureUserTier(userId, (subscription.tier as TierCode) || 'TR-02');

    const summary = await getSubscriptionSummary(userId);

    return res.json({
      success: true,
      data: {
        subscriptionId: resumed.id,
        status: resumed.status,
        summary
      }
    });
  } catch (error: any) {
    console.error('resumeSubscription error', error);
    const message = error?.message || 'Unable to resume subscription';
    return res.status(400).json({ success: false, error: message });
  }
};
export const adminListSubscriptions = async (req: Request, res: Response) => {
  try {
    // Pagination params
    const page = Math.max(parseInt(String(req.query.page ?? 1), 10) || 1, 1);

    const rawLimit = Number(req.query.limit);
    const limit = Number.isFinite(rawLimit)
      ? Math.min(Math.max(rawLimit, 1), 100)
      : 10;

    const skip = (page - 1) * limit;

    // Fetch subscriptions + total count
    const [subscriptions, total] = await Promise.all([
      SubscriptionModel.find()
        .populate('userId', 'name email tier role')
        .sort({ updatedAt: -1 })
        .skip(skip)
        .limit(limit),
      SubscriptionModel.countDocuments()
    ]);

    return res.json({
      success: true,
      data: {
        subscriptions,
        page,
        limit,
        total,
        totalPages: Math.ceil(total / limit),
        hasNext: skip + subscriptions.length < total,
        hasPrev: page > 1,
      }
    });

  } catch (error: any) {
    console.error("adminListSubscriptions error", error);
    return res.status(500).json({
      success: false,
      message: "Unable to list subscriptions",
      error,
    });
  }
};


const handleCheckoutSessionCompleted = async (session: Stripe.Checkout.Session) => {
  const subscriptionId = resolveSubscriptionId(session.subscription);
  if (!subscriptionId) {
    return;
  }
  const subscription = await retrieveStripeSubscription(subscriptionId);
  await upsertSubscriptionFromStripe(subscription);
};

const handleInvoiceEvent = async (invoice: InvoiceWithSubscription) => {
  const subscriptionId = resolveSubscriptionId(invoice.subscription);
  if (!subscriptionId) {
    return;
  }
  const subscription = await retrieveStripeSubscription(subscriptionId);
  await upsertSubscriptionFromStripe(subscription);
};

export const handleWebhook = async (req: Request, res: Response) => {
  const sig = req.headers['stripe-signature'] as string;

  if (!sig) {
    return res.status(400).json({ success: false, error: 'Missing stripe-signature header' });
  }

  let event: Stripe.Event;
  try {
    const body = req.body instanceof Buffer ? req.body : Buffer.from(JSON.stringify(req.body));
    event = verifyWebhookSignature(body, sig);
  } catch (err: any) {
    console.error('Stripe webhook signature verification failed', err);
    return res.status(400).json({ success: false, error: `Webhook Error: ${err.message}` });
  }

  try {
    switch (event.type) {
      case 'checkout.session.completed':
        await handleCheckoutSessionCompleted(event.data.object as Stripe.Checkout.Session);
        break;
      case 'customer.subscription.created':
      case 'customer.subscription.updated':
      case 'customer.subscription.deleted':
        await upsertSubscriptionFromStripe(event.data.object as Stripe.Subscription);
        break;
      case 'invoice.payment_failed':
      case 'invoice.payment_succeeded':
        await handleInvoiceEvent(event.data.object as InvoiceWithSubscription);
        break;
      default:
        console.log(`Unhandled Stripe event type: ${event.type}`);
    }

    res.json({ received: true });
  } catch (err: any) {
    console.error('handleWebhook processing error', err);
    res.status(500).json({ success: false, error: 'Webhook processing failed' });
  }
};




