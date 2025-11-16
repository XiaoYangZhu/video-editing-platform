/**
 * ProgressTracker Component
 * Displays real-time status for all video processing operations
 */

import React, { useEffect, useState } from 'react';
import apiService from '../services/api';
import { JobStatus } from '../types';
import { AnalysisResults } from './AnalysisResults';
import '../styles/ProgressTracker.css';

interface ProgressTrackerProps {
  videoId: string;
  shouldPoll: boolean;
  onComplete: (synthesizedVideoUrl: string) => void;
}

const POLLING_INTERVAL = parseInt(process.env.REACT_APP_STATUS_POLLING_INTERVAL_MS || '2000');

export const ProgressTracker: React.FC<ProgressTrackerProps> = ({ 
  videoId, 
  shouldPoll,
  onComplete 
}) => {
  const [jobStatus, setJobStatus] = useState<JobStatus | null>(null);
  const [error, setError] = useState<string>('');
  const [retryCount, setRetryCount] = useState<number>(0);
  const [isPaused, setIsPaused] = useState<boolean>(false);

  useEffect(() => {
    if (!shouldPoll || !videoId || isPaused) return;

    let intervalId: NodeJS.Timeout;
    let consecutiveErrors = 0;
    const MAX_CONSECUTIVE_ERRORS = 5;
    const ANALYSIS_POLLING_INTERVAL = 5000; // 5 seconds for analysis phase

    const pollStatus = async () => {
      try {
        const status = await apiService.getJobStatus(videoId);
        
        // During analysis phase, call analyze endpoint instead of status endpoint
        if (status.analysisStatus === 'processing' && status.analysisDimension) {
          try {
            await apiService.analyzeVideo({
              videoId,
              analysisDimension: status.analysisDimension
            });
            // Fetch updated status after analyze call
            const updatedStatus = await apiService.getJobStatus(videoId);
            setJobStatus(updatedStatus);
          } catch (analyzeErr) {
            // If analyze fails, still update with current status
            console.error('Error calling analyze endpoint:', analyzeErr);
            setJobStatus(status);
          }
        } else {
          setJobStatus(status);
        }
        
        setError('');
        consecutiveErrors = 0; // Reset error count on success

        // Check if synthesis is complete
        if (status.synthesisStatus === 'completed' && status.synthesizedVideoUrl) {
          onComplete(status.synthesizedVideoUrl);
          clearInterval(intervalId);
        }

        // Check for any errors in the job
        if (status.error) {
          setError(status.error);
          // If job has failed, stop polling
          if (status.uploadStatus === 'failed' || 
              status.analysisStatus === 'failed' || 
              status.extractionStatus === 'failed' || 
              status.synthesisStatus === 'failed') {
            clearInterval(intervalId);
            setIsPaused(true);
          }
        }
      } catch (err) {
        console.error('Error polling status:', err);
        consecutiveErrors++;
        
        if (consecutiveErrors >= MAX_CONSECUTIVE_ERRORS) {
          setError('Failed to fetch status after multiple attempts. Please check your connection.');
          clearInterval(intervalId);
          setIsPaused(true);
        } else {
          setError(`Failed to fetch status. Retrying... (${consecutiveErrors}/${MAX_CONSECUTIVE_ERRORS})`);
        }
      }
    };

    // Initial poll
    pollStatus();

    // Use analysis polling interval (5s) during analysis, otherwise use regular interval
    const pollingInterval = jobStatus?.analysisStatus === 'processing' 
      ? ANALYSIS_POLLING_INTERVAL 
      : POLLING_INTERVAL;
    
    intervalId = setInterval(pollStatus, pollingInterval);

    return () => {
      if (intervalId) {
        clearInterval(intervalId);
      }
    };
  }, [videoId, shouldPoll, onComplete, retryCount, isPaused]);

  const getStatusIcon = (status: string) => {
    switch (status) {
      case 'completed':
        return '✓';
      case 'processing':
        return '⟳';
      case 'failed':
        return '✗';
      default:
        return '○';
    }
  };

  const getStatusClass = (status: string) => {
    switch (status) {
      case 'completed':
        return 'status-completed';
      case 'processing':
        return 'status-processing';
      case 'failed':
        return 'status-failed';
      default:
        return 'status-pending';
    }
  };

  if (!jobStatus) {
    return (
      <div className="progress-tracker">
        <h2>Processing Status</h2>
        <p className="loading-text">Loading status...</p>
      </div>
    );
  }

  return (
    <div className="progress-tracker">
      <h2>Processing Status</h2>
      
      <div className="status-list">
        {/* Upload Status */}
        <div className={`status-item ${getStatusClass(jobStatus.uploadStatus)}`}>
          <span className="status-icon">{getStatusIcon(jobStatus.uploadStatus)}</span>
          <div className="status-content">
            <span className="status-label">Upload</span>
            <span className="status-value">{jobStatus.uploadStatus}</span>
          </div>
        </div>

        {/* Analysis Status */}
        <div className={`status-item ${getStatusClass(jobStatus.analysisStatus)}`}>
          <span className="status-icon">{getStatusIcon(jobStatus.analysisStatus)}</span>
          <div className="status-content">
            <span className="status-label">Analysis</span>
            <span className="status-value">{jobStatus.analysisStatus}</span>
          </div>
        </div>

        {/* Extraction Status */}
        <div className={`status-item ${getStatusClass(jobStatus.extractionStatus)}`}>
          <span className="status-icon">{getStatusIcon(jobStatus.extractionStatus)}</span>
          <div className="status-content">
            <span className="status-label">Extraction</span>
            <span className="status-value">{jobStatus.extractionStatus}</span>
          </div>
          {jobStatus.extractionStatus === 'processing' && jobStatus.extractionProgress !== undefined && (
            <div className="progress-bar-container">
              <div 
                className="progress-bar-fill" 
                style={{ width: `${jobStatus.extractionProgress}%` }}
              />
              <span className="progress-text">{jobStatus.extractionProgress}%</span>
            </div>
          )}
        </div>

        {/* Synthesis Status */}
        <div className={`status-item ${getStatusClass(jobStatus.synthesisStatus)}`}>
          <span className="status-icon">{getStatusIcon(jobStatus.synthesisStatus)}</span>
          <div className="status-content">
            <span className="status-label">Synthesis</span>
            <span className="status-value">{jobStatus.synthesisStatus}</span>
          </div>
          {jobStatus.synthesisStatus === 'processing' && jobStatus.synthesisProgress !== undefined && (
            <div className="progress-bar-container">
              <div 
                className="progress-bar-fill" 
                style={{ width: `${jobStatus.synthesisProgress}%` }}
              />
              <span className="progress-text">{jobStatus.synthesisProgress}%</span>
            </div>
          )}
        </div>
      </div>

      {/* Analysis Results - Show when analysis is completed and results are available */}
      {jobStatus.analysisStatus === 'completed' && jobStatus.analysisResult && (
        <AnalysisResults 
          segments={jobStatus.analysisResult}
          analysisDimension={jobStatus.analysisDimension}
        />
      )}

      {error && (
        <div className="error-message">
          <div className="error-content">
            <span className="error-icon">✗</span>
            <span className="error-text">{error}</span>
          </div>
          {isPaused && (
            <button 
              className="retry-button"
              onClick={() => {
                setIsPaused(false);
                setRetryCount(prev => prev + 1);
                setError('');
              }}
            >
              Retry
            </button>
          )}
        </div>
      )}

      {jobStatus.segmentCount !== undefined && jobStatus.segmentCount > 0 && (
        <div className="info-message">
          Found {jobStatus.segmentCount} segment{jobStatus.segmentCount !== 1 ? 's' : ''}
        </div>
      )}
    </div>
  );
};
