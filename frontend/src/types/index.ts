/**
 * Type definitions for the Video Intelligent Editing Platform
 */

export interface VideoSegment {
  start: string | number;  // Can be seconds (number) or HH:MM:SS format (string)
  end: string | number;    // Can be seconds (number) or HH:MM:SS format (string)
  description: string;
}

export interface JobStatus {
  videoId: string;
  fileName?: string;
  uploadStatus: 'pending' | 'processing' | 'completed' | 'failed';
  uploadTimestamp?: string;
  analysisDimension?: string;
  analysisStatus: 'pending' | 'processing' | 'completed' | 'failed';
  analysisResult?: VideoSegment[];
  extractionStatus: 'pending' | 'processing' | 'completed' | 'failed';
  extractionProgress?: number;
  segmentCount?: number;
  synthesisStatus: 'pending' | 'processing' | 'completed' | 'failed';
  synthesisProgress?: number;
  synthesizedVideoUrl?: string;
  error?: string;
  createdAt?: string;
  updatedAt?: string;
}

export interface UploadInitiateRequest {
  fileName: string;
  fileSize: number;
  contentType: string;
}

export interface UploadInitiateResponse {
  videoId: string;
  uploadUrl: string;
  uploadFields: Record<string, string>;
}

export interface AnalyzeRequest {
  videoId: string;
  analysisDimension: string;
}

export interface AnalyzeResponse {
  jobId: string;
  status: string;
}
