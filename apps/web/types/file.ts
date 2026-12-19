/**
 * File Types
 *
 * Purpose: TypeScript type definitions for files
 */

export type FileType = 'text' | 'pdf' | 'image' | 'audio' | 'video' | 'code' | 'binary';

export interface File {
  id: string;
  name: string;
  type: FileType;
  size: number;
  path: string;
  status: 'uploading' | 'indexed' | 'error' | 'processing';
  mime_type: string;
  created_at: Date;
  updated_at: Date;
  metadata?: Record<string, any>;
}

export interface FileUploadResponse {
  id: string;
  name: string;
  type: FileType;
  size: number;
  status: string;
  path: string;
  created_at: string;
}