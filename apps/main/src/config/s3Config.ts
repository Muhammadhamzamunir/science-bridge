import { S3Client } from '@aws-sdk/client-s3';

// Initialize S3 Client
export const s3Client = new S3Client({
  region: process.env.AWS_REGION || 'us-east-1',
  credentials: {
    accessKeyId: process.env.AWS_ACCESS_KEY_ID!,
    secretAccessKey: process.env.AWS_SECRET_ACCESS_KEY!,
  },
});

// Bucket names from environment variables
export const PUBLIC_BUCKET = process.env.AWS_S3_PUBLIC_BUCKET!;
export const PRIVATE_BUCKET = process.env.AWS_S3_PRIVATE_BUCKET!;

// Bucket configuration
export const S3_CONFIG = {
  public: {
    bucket: PUBLIC_BUCKET,
    region: process.env.AWS_REGION || 'us-east-1',
    acl: 'public-read' as const,
  },
  private: {
    bucket: PRIVATE_BUCKET,
    region: process.env.AWS_REGION || 'us-east-1',
    acl: 'private' as const,
    presignedUrlExpiry: 3600, // 1 hour in seconds
  },
};