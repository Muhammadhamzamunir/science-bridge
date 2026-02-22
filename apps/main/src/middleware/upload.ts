import multer from 'multer';

// Use memory storage for S3 uploads
const memoryStorage = multer.memoryStorage();

const fileFilter = (_req: any, file: any, cb: any) => {
  const allowedMimes = [
    'application/pdf',
    'text/plain',
    'image/jpeg',
    'image/jpg',
    'image/png',
    'image/gif',
    'image/webp',
    'image/svg+xml'
  ];

  const allowedExtensions = ['.pdf', '.txt', '.jpg', '.jpeg', '.png', '.gif', '.webp', '.svg', '.csv', '.xls', '.xlsx', '.doc', '.docx'];

  if (allowedMimes.includes(file.mimetype)) {
    cb(null, true);
  } else if (allowedExtensions.some(ext => file.originalname.toLowerCase().endsWith(ext))) {
    cb(null, true);
  } else {
    cb(new Error('Only PDF, TXT, and image files (JPG, PNG, GIF, WebP, SVG) are allowed'), false);
  }
};

// Single upload middleware for S3
export const upload = multer({
  storage: memoryStorage,
  fileFilter,
  limits: { fileSize: 10 * 1024 * 1024 }, // 10MB
});

// Multiple files upload
export const uploadMultiple = multer({
  storage: memoryStorage,
  fileFilter,
  limits: { fileSize: 10 * 1024 * 1024 },
});

// Image-only upload
export const uploadImage = multer({
  storage: memoryStorage,
  fileFilter: (_req: any, file: any, cb: any) => {
    const allowedMimes = ['image/jpeg', 'image/jpg', 'image/png', 'image/gif', 'image/webp'];
    if (allowedMimes.includes(file.mimetype)) {
      cb(null, true);
    } else {
      cb(new Error('Only image files are allowed'), false);
    }
  },
  limits: { fileSize: 10 * 1024 * 1024 },
});

// Document-only upload
export const uploadDocument = multer({
  storage: memoryStorage,
  fileFilter: (_req: any, file: any, cb: any) => {
    const allowedMimes = ['application/pdf', 'text/plain'];
    if (allowedMimes.includes(file.mimetype)) {
      cb(null, true);
    } else {
      cb(new Error('Only PDF and TXT files are allowed'), false);
    }
  },
  limits: { fileSize: 10 * 1024 * 1024 },
});