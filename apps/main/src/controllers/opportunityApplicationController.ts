import { Request, Response } from 'express';
import OpportunityApplication from '../models/opportunityApplication';
import Opportunity from '../models/opportunity';
import { S3Service } from '../utils/s3';

export const applyForOpportunity = async (req: Request, res: Response) => {
  try {
    const { id } = req.params;
    const userId = (req as any).user.userId; // from authMiddleware
    const { description } = req.body;
    const file = (req as any).file; // multer attaches file object

    // Check if opportunity exists
    const opportunity = await Opportunity.findById(id);
    if (!opportunity) {
      return res.status(404).json({ success: false, message: 'Opportunity Not Found-The selected opportunity does not exist.' });
    }

    // Prevent duplicate applications
    const existingApplication = await OpportunityApplication.findOne({
      opportunity: id,
      user: userId,
    });
    if (existingApplication) {
      return res.status(400).json({ success: false, message: 'Already Applied-You have already submitted an application for this opportunity.' });
    }
    let _fileUrl = null;
    let _fileKey = null;
    if(file){
      // Upload file to S3
      const result = await S3Service.uploadFile(file, 'public', 'opportunity-applications');
      _fileUrl = result.url;
      _fileKey = result.key;
    }
    
    const application = new OpportunityApplication({
      opportunity: id,
      user: userId,
      description,
      file: _fileUrl,
      fileKey: _fileKey,
      filename: file ? file?.originalname : null,
    });

    await application.save();

    res.status(201).json({success:true, message: 'Application Submitted-Your opportunity application has been submitted.', application });
  } catch (error: any) {
    res.status(500).json({success:false, message: 'Submission Failed-Unable to apply, please try again.', error: error.message });
  }
};

export const getApplicationsForOpportunity = async (req: Request, res: Response) => {
  try {
    const { id } = req.params;
    const { page = 1, limit = 10 } = req.query;

    const pageNumber = parseInt(page as string, 10) || 1;
    const pageSize = parseInt(limit as string, 10) || 10;

    const [applications, total] = await Promise.all([
      OpportunityApplication.find({ opportunity: id })
        .populate('user', 'name email avatar headline')
        .skip((pageNumber - 1) * pageSize)
        .limit(pageSize)
        .sort({ createdAt: -1 }),
      OpportunityApplication.countDocuments({ opportunity: id }),
    ]);

    res.status(200).json({
      success: true,
      message:'',
      applications,
      pagination: {
        total,
        page: pageNumber,
        totalPages: Math.ceil(total / pageSize),
      },
    });
  } catch (error: any) {
    res.status(500).json({
      success: false,
      message: 'Retrieval Failed-Unable to load applications, please try again.',
      error: error.message,
    });
  }
};

export const getUserOpportunityApplications = async (req: Request, res: Response) => {
  try {
    const userId = (req as any).user.userId;

    const applications = await OpportunityApplication.find({ user: userId })
      .sort({ createdAt: -1 });

    res.status(200).json({success:true, message:'', applications });
  } catch (error: any) {
    res.status(500).json({success:false, message: 'Retrieval Failed-Unable to load your opportunity applications, please try again.', error: error.message });
  }
};
