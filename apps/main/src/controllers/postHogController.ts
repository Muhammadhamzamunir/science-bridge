// controllers/posthogController.ts
import { Request, Response } from 'express';
import axios from 'axios';
import { posthog } from '../utils/posthog';
import { ProfileViewLog } from '../models/postHogModel';
import { IPTechnology } from '../schemas/ipTechnologies';
import path from 'path';
import dotenv from 'dotenv';
dotenv.config({ path: path.resolve(__dirname, "../../../../.env") });

const PH_QUERY_URL = `${process.env.POSTHOG_HOST_API}/api/projects/${process.env.POSTHOG_PROJECT_ID}/query/`;
const PH_AUTH = {
  headers: {
    'Content-Type': 'application/json',
    Authorization: `Bearer ${process.env.POSTHOG_PERSONAL_API_KEY}`,
  },
};

async function hogql<T = any[]>(
  sql: string,
  vars: Record<string, any> = {}
): Promise<T> {
  try {
    // For PostHog, we'll use simple string interpolation
    let query = sql;
    
    // Replace {variableName} with actual values
    Object.entries(vars).forEach(([key, value]) => {
      const placeholder = `{${key}}`;
      // Escape single quotes in the value to prevent SQL injection
      const escapedValue = typeof value === 'string' ? `'${value.replace(/'/g, "''")}'` : value;
      query = query.replace(new RegExp(placeholder.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'), 'g'), escapedValue);
    });

    const { data } = await axios.post(
      PH_QUERY_URL, // e.g. https://us.posthog.com/api/projects/12345/query/
      {
        query: { kind: 'HogQLQuery', query: query },
      },
      PH_AUTH
    );  
    return (data?.results ?? []) as T;
  } catch (error) {
    console.error('HogQL Error:', error);
    if (axios.isAxiosError(error)) {
      console.error('Response data:', error.response?.data);
      console.error('Response status:', error.response?.status);
    }
    throw error;
  }
}




export const createProfileViewImpression = async (req: Request, res: Response) => {
  try {
    const viewerUserId = (req as any).user?.userId;
    const viewedUserId = String(req.body.viewedUserId);
    const role = (req as any).user?.role ?? 'member';
    const source = String(req.body.source ?? 'direct');
    const location = req.body?.location;

    await posthog.capture({
      distinctId: viewerUserId,
      event: 'profile_view',
      properties: {
        viewed_user_id: viewedUserId,
        viewer_user_id: viewerUserId,
        viewer_role: role,
        source,
        location: location,
      },
    });
    await ProfileViewLog.findOneAndUpdate(
      { viewedUserId, viewerUserId},
      { $set: { lastSeen: new Date() }, $inc: { count: 1 } },
      { upsert: true, new: true }
    );

    return res.status(201).json({ success: true, message: 'Profile view recorded' });
  } catch (err) {
    return res.status(500).json({ success: false, message: 'Failed to record impression', error: String(err) });
  }
};

export const createPostViewImpression = async (req: Request, res: Response) => {
  try {
    const viewerUserId = (req as any).user?.userId;
    const postId = String(req.body.postId);
    const authorUserId = String(req.body.authorUserId);
    const source = String(req.body.source ?? 'feed');
    const location = req.body?.location;

    await posthog.capture({
      distinctId: viewerUserId,
      event: 'post_view',
      properties: {
        post_id: postId,
        author_user_id: authorUserId,
        viewer_user_id: viewerUserId,
        source,
        location,
      },
    });

    return res.status(201).json({ success: true, message: 'Post view recorded' });
  } catch (err) {
    return res.status(500).json({ success: false, message: 'Failed to record post view', error: String(err) });
  }
};

export const createSearchImpressions = async (req: Request, res: Response) => {
  try {
    const viewerUserId = (req as any).user?.userId;
    const query = String(req.body?.query ?? '');
    const source = String(req.body?.source ?? 'search');
    const location = req.body?.location;

    const rawIds = Array.isArray(req.body?.resultUserIds) ? req.body.resultUserIds : [];
    const resultUserIds = rawIds.filter(Boolean).map(String);

    if (resultUserIds.length === 0) {
      return res.status(400).json({ success: false, message: 'resultUserIds[] required' });
    }

    await Promise.all(
      resultUserIds.map((id: any, idx: any) =>
        posthog.capture({
          distinctId: viewerUserId,
          event: 'search_impression',
          properties: {
            query,
            result_user_id: id,
            position: idx + 1,
            source,
            location,
          },
        })
      )
    );

    return res.status(201).json({ success: true, message: 'Search impressions recorded' });
  } catch (err) {
    return res.status(500).json({ success: false, message: 'Failed to record search impressions', error: String(err) });
  }
};
export const createSearchIPTechnologiesImpression = async (req: Request, res: Response) => {
  try {
    const viewerUserId = (req as any).user?.userId;
    const IPTechnologyId = String(req.body?.IPTechnologyId ?? '');
    const source = String(req.body?.source ?? 'search');
    const location = req.body?.location;
    const query = req.body?.query ? String(req.body.query) : undefined;
    const position = Number.isFinite(req.body?.position) ? Number(req.body.position) : undefined;

    if (!IPTechnologyId) {
      return res.status(400).json({ success: false, message: 'IPTechnologyId required' });
    }

    // pull a few fields to denormalize into the event
    const ipt = await IPTechnology.findById(IPTechnologyId)
      .select('_id details.title university_name url image_url')
      .lean();

    if (!ipt) {
      return res.status(404).json({ success: false, message: 'IPTechnology not found' });
    }

    await posthog.capture({
      distinctId: viewerUserId,
      event: 'search_ip_technologies_impression',
      properties: {
        IPTechnologyId,
        ip_title: ipt.details?.title,
        ip_university: ipt.university_name,
        ip_url: ipt.url,
        ip_image_url: ipt.image_url,
        viewer_user_id: viewerUserId,
        source,
        location,
        query,
        position,
      },
    });

    return res.status(201).json({ success: true, message: 'IP technology search impression recorded' });
  } catch (err) {
    return res.status(500).json({
      success: false,
      message: 'Failed to record search impression',
      error: String(err),
    });
  }
};


export const getUserDashboardAnalytics = async (req: Request, res: Response) => {
  try {
    const userId = req?.user?.userId;
    if (!userId) {
      return res.status(400).json({ success: false, message: 'userId is required' });
    }

    const readCount = (rows?: Array<[number]>): number => Number(rows?.[0]?.[0] ?? 0);

    const views7dRows = await hogql<Array<[number]>>(
      `SELECT count() FROM events 
       WHERE event = 'profile_view' 
         AND properties.viewed_user_id = {u}
         AND timestamp >= toDateTime(now()) - INTERVAL 7 DAY`,
      { u: String(userId) }
    );
    const views7d = readCount(views7dRows);

    const viewsPrev7dRows = await hogql<Array<[number]>>(
      `SELECT count() FROM events 
       WHERE event = 'profile_view' 
         AND properties.viewed_user_id = {u}
         AND timestamp >= toDateTime(now()) - INTERVAL 14 DAY
         AND timestamp < toDateTime(now()) - INTERVAL 7 DAY`,
      { u: String(userId) }
    );
    const viewsPrev7d = readCount(viewsPrev7dRows);

    // const pctChange =
    //   viewsPrev7d === 0 ? 100 : Math.round(((views7d - viewsPrev7d) / viewsPrev7d) * 10000) / 100;

    const postViews7d = readCount(
      await hogql<Array<[number]>>(
        `SELECT count() FROM events 
         WHERE event = 'post_view' 
           AND properties.author_user_id = {u}
           AND timestamp >= toDateTime(now()) - INTERVAL 7 DAY`,
        { u: String(userId) }
      )
    );

    const searchApps7d = readCount(
      await hogql<Array<[number]>>(
        `SELECT count() FROM events 
         WHERE event = 'search_impression' 
           AND properties.result_user_id = {u}
           AND timestamp >= toDateTime(now()) - INTERVAL 7 DAY`,
        { u: String(userId) }
      )
    );

    const segmentsRows = await hogql<Array<[string, number]>>(
      `WITH base AS (
         SELECT coalesce(properties.viewer_role, 'unknown') AS role
         FROM events
         WHERE event = 'profile_view' 
           AND properties.viewed_user_id = {u}
           AND timestamp >= toDateTime(now()) - INTERVAL 30 DAY
       )
       SELECT role, round(100 * count() / sum(count()) OVER (), 1) AS pct
       FROM base
       GROUP BY role
       ORDER BY pct DESC
       LIMIT 5`,
      { u: String(userId) }
    );
    const topViewerSegments = segmentsRows.map(([role, pct]) => ({ role, pct }));

    const recentRows = await hogql<Array<[string, string]>>(
      `SELECT properties.viewer_user_id AS viewer_id, max(timestamp) AS last_seen
       FROM events
       WHERE event = 'profile_view' 
         AND properties.viewed_user_id = {u}
         AND properties.viewer_user_id != ''
       GROUP BY viewer_id 
       ORDER BY last_seen DESC 
       LIMIT 5`,
      { u: String(userId) }
    );
    const recentViewers = recentRows.map(([viewer_id, last_seen]) => ({ viewer_id, last_seen }));
    // ------- NEW: Top searched IP Technologies (global) -------
    // (All-time; add a date filter if you want a window, e.g. last 30 days)  
    const topIPRows = await hogql<Array<[string, number]>>(
      `SELECT properties.IPTechnologyId AS ip_id, count() AS impressions
       FROM events
       WHERE event = 'search_ip_technologies_impression'
         AND properties.IPTechnologyId != ''
       GROUP BY ip_id
       ORDER BY impressions DESC
       LIMIT 5`
    );

    const topIds = topIPRows.map(([ip_id]) => ip_id).filter(Boolean);
    const ipDocs = await IPTechnology.find(
      { _id: { $in: topIds } },
      { _id: 1, 'details.title': 1, university_name: 1, url: 1, image_url: 1 }
    ).lean();

    const ipDocById = new Map(ipDocs.map(d => [String(d._id), d]));

    const topSearchedIPTechnologies = topIPRows.map(([ip_id, impressions]) => {
      const doc = ipDocById.get(String(ip_id));
      return {
        id: ip_id,
        impressions,
        title: doc?.details?.title ?? null,
        university: doc?.university_name ?? null,
        url: doc?.url ?? null,
        image_url: doc?.image_url ?? null,
      };
    });


    return res.json({
      success: true,
      message: 'user dashboard analytics fetched successfully',
      data: {
        profileViews: { value: views7d, /*pctChange */ },
        recentPostViews: { value: postViews7d },
        searchAppearances: { value: searchApps7d },
        topViewerSegments,
        recentViewers,
        topSearchedIPTechnologies,
      },
    });
  } catch (err) {
    return res
      .status(500)
      .json({ success: false, message: 'Failed to fetch analytics', error: String(err) });
  }
};


