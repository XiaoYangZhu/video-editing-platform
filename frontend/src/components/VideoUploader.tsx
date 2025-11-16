/**
 * VideoUploader Component
 * Handles video file selection, validation, and upload to S3
 */

import React, { useState, useRef, DragEvent, ChangeEvent } from 'react';
import apiService from '../services/api';
import '../styles/VideoUploader.css';

interface VideoUploaderProps {
  onUploadComplete: (videoId: string, fileName: string) => void;
}

const MAX_FILE_SIZE_GB = parseInt(process.env.REACT_APP_MAX_VIDEO_SIZE_GB || '5');
const MAX_FILE_SIZE_BYTES = MAX_FILE_SIZE_GB * 1024 * 1024 * 1024;
const SUPPORTED_FORMATS = (process.env.REACT_APP_SUPPORTED_VIDEO_FORMATS || 'video/mp4,video/quicktime,video/x-msvideo').split(',');

export const VideoUploader: React.FC<VideoUploaderProps> = ({ onUploadComplete }) => {
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [uploadProgress, setUploadProgress] = useState<number>(0);
  const [uploadStatus, setUploadStatus] = useState<'idle' | 'uploading' | 'success' | 'error'>('idle');
  const [errorMessage, setErrorMessage] = useState<string>('');
  const [isDragging, setIsDragging] = useState<boolean>(false);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const validateFile = (file: File): string | null => {
    // Validate file type
    if (!SUPPORTED_FORMATS.includes(file.type)) {
      return `Unsupported file type. Please upload MP4, MOV, or AVI files.`;
    }

    // Validate file size
    if (file.size > MAX_FILE_SIZE_BYTES) {
      return `File size exceeds ${MAX_FILE_SIZE_GB}GB limit. Please upload a smaller file.`;
    }

    return null;
  };

  const handleFileSelect = (file: File) => {
    const validationError = validateFile(file);
    
    if (validationError) {
      setErrorMessage(validationError);
      setUploadStatus('error');
      return;
    }

    setSelectedFile(file);
    setErrorMessage('');
    setUploadStatus('idle');
    setUploadProgress(0);
  };

  const handleFileInputChange = (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    if (file) {
      handleFileSelect(file);
    }
  };

  const handleDragEnter = (event: DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    event.stopPropagation();
    setIsDragging(true);
  };

  const handleDragLeave = (event: DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    event.stopPropagation();
    setIsDragging(false);
  };

  const handleDragOver = (event: DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    event.stopPropagation();
  };

  const handleDrop = (event: DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    event.stopPropagation();
    setIsDragging(false);

    const file = event.dataTransfer.files?.[0];
    if (file) {
      handleFileSelect(file);
    }
  };

  const handleUpload = async () => {
    if (!selectedFile) {
      setErrorMessage('Please select a file first');
      setUploadStatus('error');
      return;
    }

    try {
      setUploadStatus('uploading');
      setUploadProgress(0);
      setErrorMessage('');

      // Step 1: Initiate upload and get presigned URL
      const initiateResponse = await apiService.initiateUpload({
        fileName: selectedFile.name,
        fileSize: selectedFile.size,
        contentType: selectedFile.type,
      });

      // Step 2: Upload file directly to S3
      await apiService.uploadToS3(
        initiateResponse.uploadUrl,
        initiateResponse.uploadFields,
        selectedFile,
        (progress) => {
          setUploadProgress(progress);
        }
      );

      // Step 3: Upload complete
      setUploadStatus('success');
      setUploadProgress(100);
      
      // Notify parent component
      onUploadComplete(initiateResponse.videoId, selectedFile.name);
      
    } catch (error) {
      console.error('Upload error:', error);
      setUploadStatus('error');
      setErrorMessage(
        error instanceof Error 
          ? error.message 
          : 'Upload failed. Please try again.'
      );
    }
  };

  const handleBrowseClick = () => {
    fileInputRef.current?.click();
  };

  const formatFileSize = (bytes: number): string => {
    if (bytes === 0) return '0 Bytes';
    const k = 1024;
    const sizes = ['Bytes', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return Math.round(bytes / Math.pow(k, i) * 100) / 100 + ' ' + sizes[i];
  };

  return (
    <div className="video-uploader">
      <h2>Upload Video</h2>
      
      <div
        className={`drop-zone ${isDragging ? 'dragging' : ''} ${selectedFile ? 'has-file' : ''}`}
        onDragEnter={handleDragEnter}
        onDragLeave={handleDragLeave}
        onDragOver={handleDragOver}
        onDrop={handleDrop}
        onClick={handleBrowseClick}
      >
        <input
          ref={fileInputRef}
          type="file"
          accept={SUPPORTED_FORMATS.join(',')}
          onChange={handleFileInputChange}
          style={{ display: 'none' }}
        />
        
        {!selectedFile ? (
          <div className="drop-zone-content">
            <div className="upload-icon">📹</div>
            <p className="drop-zone-text">
              Drag and drop your video here, or click to browse
            </p>
            <p className="drop-zone-hint">
              Supported formats: MP4, MOV, AVI (Max {MAX_FILE_SIZE_GB}GB)
            </p>
          </div>
        ) : (
          <div className="file-info">
            <div className="file-icon">📄</div>
            <div className="file-details">
              <p className="file-name">{selectedFile.name}</p>
              <p className="file-size">{formatFileSize(selectedFile.size)}</p>
            </div>
          </div>
        )}
      </div>

      {selectedFile && uploadStatus === 'idle' && (
        <button className="upload-button" onClick={handleUpload}>
          Start Upload
        </button>
      )}

      {uploadStatus === 'uploading' && (
        <div className="upload-progress">
          <div className="progress-bar-container">
            <div 
              className="progress-bar-fill" 
              style={{ width: `${uploadProgress}%` }}
            />
          </div>
          <p className="progress-text">{uploadProgress}% uploaded</p>
        </div>
      )}

      {uploadStatus === 'success' && (
        <div className="status-message success">
          ✓ Upload successful! Your video is ready for analysis.
        </div>
      )}

      {uploadStatus === 'error' && errorMessage && (
        <div className="status-message error">
          <div className="error-content">
            <span>✗ {errorMessage}</span>
          </div>
          <button className="retry-button" onClick={handleUpload}>
            Retry Upload
          </button>
        </div>
      )}
    </div>
  );
};
