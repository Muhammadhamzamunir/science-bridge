import { NextFunction, Request, Response } from 'express';
import { getSubscriptionSummary, hasReachedLimit, UsageSnapshot } from '../services/subscriptionService';

export enum UsageFeature {
  EQUITABLE_FOLDERS = 'equitable:folders',
  EQUITABLE_FILES = 'equitable:files',
  LICENSIFY_FOLDERS = 'licensify:folders',
  LICENSIFY_FILES = 'licensify:files'
}

const FEATURE_MAP: Record<UsageFeature, { module: keyof UsageSnapshot; resource: 'folders' | 'files' }> = {
  [UsageFeature.EQUITABLE_FOLDERS]: { module: 'equitable', resource: 'folders' },
  [UsageFeature.EQUITABLE_FILES]: { module: 'equitable', resource: 'files' },
  [UsageFeature.LICENSIFY_FOLDERS]: { module: 'licensify', resource: 'folders' },
  [UsageFeature.LICENSIFY_FILES]: { module: 'licensify', resource: 'files' }
};

export const enforceUsageLimit = (feature: UsageFeature) => {
  return async (req: any, res: Response, next: NextFunction) => {
    try {
      const userId = req.user?.userId;
      if (!userId) {
        return res.status(401).json({
          success: false,
          error: 'Authentication required'
        });
      }

      const summary = await getSubscriptionSummary(userId);
      const map = FEATURE_MAP[feature];
      const isAtLimit = hasReachedLimit(summary.usage, summary.usageLimits, map.module, map.resource);

      if (isAtLimit) {
        return res.status(403).json({
          success: false,
          error: `Tier ${summary.tier} reached the limit for ${map.module} ${map.resource}. Upgrade to unlock more capacity.`
        });
      }

      res.locals.subscriptionSummary = summary;
      next();
    } catch (error: any) {
      console.error('Usage limit middleware error', error);
      res.status(500).json({
        success: false,
        error: error.message || 'Unable to verify subscription limits'
      });
    }
  };
};
