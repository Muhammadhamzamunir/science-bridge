import axios from 'axios';
import { Request, Response } from 'express';
import mongoose from 'mongoose';
import { DiligenceBridgeReport } from '../models/diligenceBridgeReport';

const DILIGENCE_API_BASE_URL = process.env.DILIGENCE_API_BASE_URL || 'http://localhost:6950';
const DILIGENCE_API_KEY = process.env.DILIGENCE_API_KEY;
const buildHeaders = (extra?: Record<string, string>) => ({
  ...(DILIGENCE_API_KEY ? { 'X-API-Key': DILIGENCE_API_KEY } : {}),
  ...(extra || {})
});

export const authViaDiligenceBridge = async (req: any, res: Response) => {
  try {
    const userId = req.user?.userId;
    const { IpId } = req.body;
    const response = await axios.post(
      `${DILIGENCE_API_BASE_URL}/run`,
      { userId, IpId },
      { headers: buildHeaders() }
    );
    // Return the job_id, status, and message from the Python backend
    res.status(200).json(response.data);
  } catch (error: any) {
    if (error.response) {
      if (error.response.status === 401) {
        res.status(401).json({
          error: 'DiligenceBridge authentication failed',
          message: 'Missing or invalid API key for DiligenceBridge. '
        });
        return;
      }
      res.status(error.response.status).send('Upstream error');
      return;
    }
    res.status(500).send('Failed to reach diligenceBridge');
  }
};

export const listDiligenceReports = async (req: Request, res: Response) => {
  try {
    const userId = (req as any).user?.userId;
    if (!userId) {
      res.status(401).json({ error: 'Unauthorized' });
      return;
    }

    const IpId = (req.query.IpId as string) || undefined;
    const query: any = { userId };
    if (IpId) query.IpId = IpId;

    const reports = await DiligenceBridgeReport.find(query)
      .sort({ created_at: -1 })
      .select({ __v: 0 })
      .lean();
  res.status(200).json(reports);
  } catch (err) {
    res.status(500).json({ error: 'Failed to list diligence reports' });
  }
};


export const streamDiligenceJob = async (req: Request, res: Response) => {
  try {
    const { jobId } = req.params;
    const stream = await axios({
      method: 'get',
      url: `${DILIGENCE_API_BASE_URL}/${jobId}/stream`,
      responseType: 'stream',
      headers: buildHeaders({ 'Accept': 'text/event-stream' })
    });
    res.setHeader('Content-Type', 'text/event-stream');
    stream.data.pipe(res);
  } catch (error: any) {
    if (error.response) {
      if (error.response.status === 401) {
        res.status(401).json({
          error: 'DiligenceBridge authentication failed',
          message: 'Missing or invalid API key for DiligenceBridge stream. Set DILIGENCE_API_KEY in the Node environment.'
        });
        return;
      }
      res.status(error.response.status).send('Upstream error');
      return;
    }
    res.status(500).send('Failed to reach diligenceBridge');
  }
};
