/**
 * API Service for Video Intelligent Editing Platform
 * Handles all backend API communications
 */

import axios, { AxiosInstance } from 'axios';
import {
  UploadInitiateRequest,
  UploadInitiateResponse,
  AnalyzeRequest,
  AnalyzeResponse,
  JobStatus,
} from '../types';

class ApiService {
  private client: AxiosInstance;
  private apiEndpoint: string;

  constructor() {
    this.apiEndpoint = process.env.REACT_APP_API_ENDPOINT || '';
    
    // Debug logging
    console.log('API Endpoint:', this.apiEndpoint);
    console.log('Environment:', process.env.REACT_APP_API_ENDPOINT);
    
    if (!this.apiEndpoint) {
      console.error('WARNING: API endpoint is not configured!');
    }
    
    this.client = axios.create({
      baseURL: this.apiEndpoint,
      timeout: 30000,
      headers: {
        'Content-Type': 'application/json',
      },
    });

    // Add retry logic for failed requests
    this.client.interceptors.response.use(
      (response) => response,
      async (error) => {
        const config = error.config;
        
        // Retry logic for network errors or 5xx errors
        if (!config || !config.retry) {
          config.retry = 0;
        }
        
        if (config.retry < 3 && (error.code === 'ECONNABORTED' || error.response?.status >= 500)) {
          config.retry += 1;
          const delay = Math.pow(2, config.retry) * 1000; // Exponential backoff
          await new Promise((resolve) => setTimeout(resolve, delay));
          return this.client(config);
        }
        
        // Transform error to user-friendly message
        return Promise.reject(this.transformError(error));
      }
    );
  }

  /**
   * Transform API errors into user-friendly messages
   */
  private transformError(error: any): Error {
    if (error.response) {
      // Server responded with error status
      const status = error.response.status;
      const data = error.response.data;
      
      if (status === 400) {
        return new Error(data.error || data.message || 'Invalid request. Please check your input.');
      } else if (status === 404) {
        return new Error(data.error || 'Resource not found.');
      } else if (status === 500) {
        return new Error(data.message || 'Server error. Please try again later.');
      } else if (status === 503) {
        return new Error('Service temporarily unavailable. Please try again.');
      }
      
      return new Error(data.error || data.message || `Request failed with status ${status}`);
    } else if (error.request) {
      // Request made but no response received
      return new Error('Network error. Please check your connection and try again.');
    } else {
      // Something else happened
      return new Error(error.message || 'An unexpected error occurred.');
    }
  }

  /**
   * Initiate video upload and get presigned URL
   */
  async initiateUpload(request: UploadInitiateRequest): Promise<UploadInitiateResponse> {
    const response = await this.client.post<UploadInitiateResponse>(
      '/upload/initiate',
      request
    );
    return response.data;
  }

  /**
   * Upload file directly to S3 using presigned URL
   */
  async uploadToS3(
    url: string,
    fields: Record<string, string>,
    file: File,
    onProgress?: (progress: number) => void
  ): Promise<void> {
    const formData = new FormData();
    
    // Add all fields from presigned URL
    Object.entries(fields).forEach(([key, value]) => {
      formData.append(key, value);
    });
    
    // Add file last
    formData.append('file', file);

    return new Promise((resolve, reject) => {
      const xhr = new XMLHttpRequest();

      xhr.upload.addEventListener('progress', (event) => {
        if (event.lengthComputable && onProgress) {
          const progress = Math.round((event.loaded / event.total) * 100);
          onProgress(progress);
        }
      });

      xhr.addEventListener('load', () => {
        if (xhr.status >= 200 && xhr.status < 300) {
          resolve();
        } else {
          reject(new Error(`Upload failed with status ${xhr.status}`));
        }
      });

      xhr.addEventListener('error', () => {
        reject(new Error('Upload failed due to network error'));
      });

      xhr.addEventListener('abort', () => {
        reject(new Error('Upload was aborted'));
      });

      xhr.open('POST', url);
      xhr.send(formData);
    });
  }

  /**
   * Trigger video analysis with specified dimension
   */
  async analyzeVideo(request: AnalyzeRequest): Promise<AnalyzeResponse> {
    const response = await this.client.post<AnalyzeResponse>('/analyze', request);
    return response.data;
  }

  /**
   * Get job status for a video
   */
  async getJobStatus(videoId: string): Promise<JobStatus> {
    const response = await this.client.get<JobStatus>(`/status/${videoId}`);
    return response.data;
  }
}

const apiService = new ApiService();
export default apiService;
