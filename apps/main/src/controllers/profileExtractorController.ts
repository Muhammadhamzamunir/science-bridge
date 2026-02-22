import { Request, Response } from 'express';
import axios from 'axios';


export const extractProfileData = async (req: Request, res: Response) => {
  try {
    const userId = (req as any).user?.userId;
    if (!userId) {
      res.status(401).json({ error: 'Unauthorized' });
      return;
    }

    const profileUrl = (req.body?.profileUrl as string)
    if (!profileUrl) {
      res.status(400).json({ error: 'Missing required parameter: profileUrl (or url as query)' });
      return;
    }

    const token = process.env.APIFY_TOKEN;
    if (!token) {
      res.status(500).json({ error: 'APIFY token not configured. Set APIFY_TOKEN in environment.' });
      return;
    }

    const actor = process.env.APIFY_LINKEDIN_ACTOR || 'apimaestro~linkedin-profile-detail';
    const endpoint = `https://api.apify.com/v2/acts/${encodeURIComponent(actor)}/run-sync-get-dataset-items?token=${encodeURIComponent(token)}`;

    const input: any =  { "username": profileUrl, includeEmail: true };

    const apifyResp = await axios.post(endpoint, input, {
      headers: { 'Content-Type': 'application/json', 'Accept': 'application/json' },
      timeout: 60000
    });
    
    // The actor returns an array of dataset items; return as-is
    res.status(200).json({success: true, data: apifyResp.data});
  } catch (error: any) {
    if (error.response) {
      res.status(error.response.status || 502).json({
        error: 'Upstream error from profile extractor',
        details: error.response.data || error.message,
        success: false
      });
      return;
    }
    res.status(500).json({ success: false, error: 'Failed to extract profile data', details: error?.message });
  }
};


const OUR_PUBLIC_S3_PREFIXES = [
  "https://sciencebridge-public.s3.us-east-2.amazonaws.com/",
]

export function isOurHostedUrl(url: string) {
  const u = url.trim().toLowerCase()
  return OUR_PUBLIC_S3_PREFIXES.some((p) => u.startsWith(p.toLowerCase()))
}
