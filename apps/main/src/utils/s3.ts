import { PutObjectCommand, DeleteObjectCommand, GetObjectCommand } from '@aws-sdk/client-s3';
import { getSignedUrl } from '@aws-sdk/s3-request-presigner';
import { s3Client, S3_CONFIG } from '../config/s3Config';
import path from 'path';
import { v4 as uuidv4 } from 'uuid';
import axios from 'axios';

export type BucketType = 'public' | 'private';

export interface UploadResult {
  key: string;
  url: string;
  bucket: string;
  isPublic: boolean;
}

export class S3Service {
  /**
   * Upload file to S3 bucket
   */
  static async uploadFile(
    file: Express.Multer.File,
    bucketType: BucketType,
    folder?: string
  ): Promise<UploadResult> {
    const config = S3_CONFIG[bucketType];
    const fileExtension = path.extname(file.originalname);
    const fileName = `${uuidv4()}${fileExtension}`;
    const key = folder ? `${folder}/${fileName}` : fileName;

    const command = new PutObjectCommand({
      Bucket: config.bucket,
      Key: key,
      Body: file.buffer,
      ContentType: file.mimetype,
    //   ...(bucketType === 'public' && { ACL: config.acl }),
    });

    await s3Client.send(command);

    const url = bucketType === 'public'
      ? `https://${config.bucket}.s3.${config.region}.amazonaws.com/${key}`
      : key; // For private, return key only

    return {
      key,
      url,
      bucket: config.bucket,
      isPublic: bucketType === 'public',
    };
  }

  /**
   * Generate presigned URL for private files
   */
  static async getPresignedUrl(key: string, expiresIn?: number): Promise<string> {
    const command = new GetObjectCommand({
      Bucket: S3_CONFIG.private.bucket,
      Key: key,
    });

    const url = await getSignedUrl(
      s3Client,
      command,
      { expiresIn: expiresIn || S3_CONFIG.private.presignedUrlExpiry }
    );

    return url;
  }

  /**
   * Delete file from S3
   */
  static async deleteFile(key: string, bucketType: BucketType): Promise<{ success: boolean; key: string; bucket: string; error?: string }> {
    const config = S3_CONFIG[bucketType];
    const command = new DeleteObjectCommand({
      Bucket: config.bucket,
      Key: key,
    });
    try {
      await s3Client.send(command);
      return { success: true, key, bucket: config.bucket };
    } catch (error) {
      return { success: false, key, bucket: config.bucket, error: error instanceof Error ? error.message : String(error) };
    }
  }

  /**
   * Upload buffer to S3 (useful for file processing)
   */
  static async uploadBuffer(
    buffer: Buffer,
    fileName: string,
    mimeType: string,
    bucketType: BucketType,
    folder?: string
  ): Promise<UploadResult> {
    const config = S3_CONFIG[bucketType];
    const key = folder ? `${folder}/${fileName}` : fileName;

    const command = new PutObjectCommand({
      Bucket: config.bucket,
      Key: key,
      Body: buffer,
      ContentType: mimeType,
    });

    await s3Client.send(command);

    const url = bucketType === 'public'
      ? `https://${config.bucket}.s3.${config.region}.amazonaws.com/${key}`
      : key;

    return {
      key,
      url,
      bucket: config.bucket,
      isPublic: bucketType === 'public',
    };
  }
}


const isHttpUrl = (v: any) => typeof v === "string" && /^https?:\/\//i.test(v.trim())

// Optional: don't re-upload if it's already your bucket / CDN
export function isOurHostedUrl(url: string) {
  const u = url.toLowerCase()
  return (
    u.includes(".amazonaws.com/") ||
    u.includes("cloudfront.net/") ||
    u.includes("yourdomain.com/") // if you proxy images
  )
}

// Derive an extension from content-type (fallback to parsing URL)
function extFromContentType(contentType?: string, url?: string) {
  const ct = (contentType || "").toLowerCase()
  if (ct.includes("image/jpeg")) return ".jpg"
  if (ct.includes("image/jpg")) return ".jpg"
  if (ct.includes("image/png")) return ".png"
  if (ct.includes("image/webp")) return ".webp"
  if (ct.includes("image/gif")) return ".gif"
  if (ct.includes("image/svg")) return ".svg"

  if (url) {
    const parsed = path.extname(new URL(url).pathname)
    if (parsed) return parsed
  }
  return ".jpg"
}

export async function uploadRemoteImageToS3(
  urlRaw: string,
  bucketType: "public" | "private" = "public",
  folder = "profiles",
): Promise<{ url: string; key: string } | null> {
  const url = (urlRaw || "").trim()
  if (!/^https?:\/\//i.test(url)) return null

  try {
    const resp = await axios.get<ArrayBuffer>(url, {
      responseType: "arraybuffer",
      timeout: 20_000,
      maxRedirects: 5,
      headers: {
        "User-Agent":
          "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123 Safari/537.36",
        Accept: "image/avif,image/webp,image/apng,image/*,*/*;q=0.8",
      },
      validateStatus: (s) => s >= 200 && s < 300,
    })

    const contentType = String(resp.headers["content-type"] || "").toLowerCase()
    if (!contentType.startsWith("image/")) {
      console.warn("[uploadRemoteImageToS3] Not an image:", { url, contentType })
      return null
    }

    const buffer = Buffer.from(resp.data)

    const ext =
      contentType.includes("png") ? ".png" :
      contentType.includes("jpeg") ? ".jpg" :
      contentType.includes("jpg") ? ".jpg" :
      contentType.includes("webp") ? ".webp" :
      contentType.includes("gif") ? ".gif" : ".jpg"

    const fileName = `${uuidv4()}${ext}`

    const uploaded = await S3Service.uploadBuffer(buffer, fileName, contentType, bucketType, folder)
    return { url: uploaded.url, key: uploaded.key }
  } catch (err: any) {
    // Log useful info (don’t crash patch)
    const status = err?.response?.status
    const ct = err?.response?.headers?.["content-type"]
    const dataPreview =
      typeof err?.response?.data === "string"
        ? err.response.data.slice(0, 200)
        : undefined

    console.error("[uploadRemoteImageToS3] download failed", {
      url,
      message: err?.message,
      code: err?.code,
      status,
      ct,
      dataPreview,
    })

    return null
  }
}

