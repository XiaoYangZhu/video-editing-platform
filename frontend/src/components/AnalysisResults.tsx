/**
 * AnalysisResults Component
 * Displays the video analysis results with segment details
 */

import React from 'react';
import { VideoSegment } from '../types';
import '../styles/AnalysisResults.css';

interface AnalysisResultsProps {
  segments: VideoSegment[];
  analysisDimension?: string;
}

export const AnalysisResults: React.FC<AnalysisResultsProps> = ({ 
  segments, 
  analysisDimension 
}) => {
  const formatTime = (timeString: string | number): string => {
    // Handle seconds format (number or string of seconds)
    if (typeof timeString === 'number' || !timeString.includes(':')) {
      const totalSeconds = typeof timeString === 'number' ? timeString : parseInt(timeString);
      const hours = Math.floor(totalSeconds / 3600);
      const minutes = Math.floor((totalSeconds % 3600) / 60);
      const seconds = totalSeconds % 60;
      
      if (hours > 0) {
        return `${hours}:${minutes.toString().padStart(2, '0')}:${seconds.toString().padStart(2, '0')}`;
      } else {
        return `${minutes}:${seconds.toString().padStart(2, '0')}`;
      }
    }
    
    // Handle HH:MM:SS or HH:MM:SS:FF format
    const parts = timeString.split(':');
    if (parts.length >= 3) {
      const hours = parseInt(parts[0]);
      const minutes = parseInt(parts[1]);
      const seconds = parseInt(parts[2]);
      
      if (hours > 0) {
        return `${hours}:${minutes.toString().padStart(2, '0')}:${seconds.toString().padStart(2, '0')}`;
      } else {
        return `${minutes}:${seconds.toString().padStart(2, '0')}`;
      }
    }
    return timeString;
  };

  const calculateDuration = (start: string | number, end: string | number): string => {
    try {
      let startSeconds: number;
      let endSeconds: number;
      
      // Handle seconds format
      if (typeof start === 'number' || !start.toString().includes(':')) {
        startSeconds = typeof start === 'number' ? start : parseInt(start.toString());
      } else {
        const startParts = start.split(':').map(p => parseInt(p));
        startSeconds = (startParts[0] || 0) * 3600 + (startParts[1] || 0) * 60 + (startParts[2] || 0);
      }
      
      if (typeof end === 'number' || !end.toString().includes(':')) {
        endSeconds = typeof end === 'number' ? end : parseInt(end.toString());
      } else {
        const endParts = end.split(':').map(p => parseInt(p));
        endSeconds = (endParts[0] || 0) * 3600 + (endParts[1] || 0) * 60 + (endParts[2] || 0);
      }
      
      const durationSeconds = endSeconds - startSeconds;
      
      if (durationSeconds >= 60) {
        const minutes = Math.floor(durationSeconds / 60);
        const seconds = durationSeconds % 60;
        return `${minutes}m ${seconds}s`;
      } else {
        return `${durationSeconds}s`;
      }
    } catch (error) {
      return 'Unknown';
    }
  };

  if (!segments || segments.length === 0) {
    return (
      <div className="analysis-results">
        <div className="analysis-header">
          <h3>Analysis Results</h3>
          {analysisDimension && (
            <p className="analysis-dimension">Searched for: "{analysisDimension}"</p>
          )}
        </div>
        <div className="no-results">
          <div className="no-results-icon">🔍</div>
          <p className="no-results-text">No segments found matching the analysis criteria</p>
          <p className="no-results-hint">Try analyzing with different keywords or criteria</p>
        </div>
      </div>
    );
  }

  return (
    <div className="analysis-results">
      <div className="analysis-header">
        <h3>Analysis Results</h3>
        {analysisDimension && (
          <p className="analysis-dimension">Searched for: "{analysisDimension}"</p>
        )}
        <p className="results-summary">
          Found {segments.length} segment{segments.length !== 1 ? 's' : ''} matching your criteria
        </p>
      </div>

      <div className="segments-list">
        {segments.map((segment, index) => (
          <div key={index} className="segment-item">
            <div className="segment-header">
              <div className="segment-number">#{index + 1}</div>
              <div className="segment-timing">
                <span className="time-range">
                  {formatTime(segment.start)} - {formatTime(segment.end)}
                </span>
                <span className="duration">
                  ({calculateDuration(segment.start, segment.end)})
                </span>
              </div>
            </div>
            <div className="segment-description">
              <p>{segment.description}</p>
            </div>
          </div>
        ))}
      </div>

      <div className="analysis-footer">
        <div className="next-step-info">
          <div className="info-icon">ℹ️</div>
          <p>These segments will be extracted and combined into your final video</p>
        </div>
      </div>
    </div>
  );
};