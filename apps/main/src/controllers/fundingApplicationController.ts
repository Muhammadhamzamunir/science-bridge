import { Request, Response } from 'express';
import Funding from '../models/funding';
import FundingApplication from '../models/fundingApplication';
import { S3Service } from '../utils/s3';

export const applyForFunding = async (req: Request, res: Response) => {
  try {
    const { id } = req.params;
    const userId = (req as any).user.userId; // from authMiddleware
    const { description,applyVia } = req.body;
    const file = (req as any).file; // multer attaches file object

    // Check if funding exists
    const funding = await Funding.findById(id);
    if (!funding) {
      return res.status(404).json({ success: false, message: 'Funding Not Found-The selected funding opportunity does not exist.' });
    }

    // Prevent duplicate applications
    const existingApplication = await FundingApplication.findOne({
      funding: id,
      user: userId,
    });
    if (existingApplication) {
      return res.status(400).json({ success: false, message: 'Already Applied-You have already submitted an application for this funding.' });
    }

    let _fileUrl = null;
    let _fileKey = null;
    if(file){
      // Upload file to S3
      const result = await S3Service.uploadFile(file, 'public', 'funding-applications');
      _fileUrl = result.url;
      _fileKey = result.key;
    }
    
    const application = new FundingApplication({
      funding: id,
      user: userId,
      description:description?description:null,
      applyVia,
      file: _fileUrl,
      fileKey: _fileKey,
      filename:file?file?.originalname:null
    });

    await application.save();

    res.status(201).json({success:true, message: 'Application Submitted-Your funding application has been submitted.', application });
  } catch (error: any) {
    res.status(500).json({success:false, message: 'Submission Failed-Unable to apply, please try again.', error: error.message });
  }
};

export const getApplicationsForFunding = async (req: Request, res: Response) => {
  try {
    const { id } = req.params;
    const { page = 1, limit = 10, type } = req.query; // type = 'internal' | 'external'

    const query: any = { funding: id };
    if (type) {
      query.applyVia = type;
    }

    const pageNumber = parseInt(page as string, 10) || 1;
    const pageSize = parseInt(limit as string, 10) || 10;

    const [applications, total] = await Promise.all([
      FundingApplication.find(query)
        .populate('user', 'name email avatar headline')
        .skip((pageNumber - 1) * pageSize)
        .limit(pageSize)
        .sort({ createdAt: -1 }),
      FundingApplication.countDocuments(query),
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


export const getUserFundingApplications = async (req: Request, res: Response) => {
  try {
    const userId = (req as any).user.userId;

    const applications = await FundingApplication.find({ user: userId })
      .sort({ createdAt: -1 });

    res.status(200).json({success:true, message:'', applications });
  } catch (error: any) {
    res.status(500).json({success:false, message: 'Retrieval Failed-Unable to load your funding applications, please try again.', error: error.message });
  }
};
