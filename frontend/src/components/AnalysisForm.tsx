/**
 * AnalysisForm Component
 * Allows users to specify analysis dimensions and trigger video analysis
 */

import React, { useState, FormEvent } from 'react';
import apiService from '../services/api';
import '../styles/AnalysisForm.css';

interface AnalysisFormProps {
  videoId: string;
  onAnalysisStart: () => void;
}

export const AnalysisForm: React.FC<AnalysisFormProps> = ({ videoId, onAnalysisStart }) => {
  const [analysisDimension, setAnalysisDimension] = useState<string>('');
  const [isLoading, setIsLoading] = useState<boolean>(false);
  const [status, setStatus] = useState<'idle' | 'success' | 'error'>('idle');
  const [errorMessage, setErrorMessage] = useState<string>('');

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();

    if (!analysisDimension.trim()) {
      setErrorMessage('Please enter an analysis dimension');
      setStatus('error');
      return;
    }

    try {
      setIsLoading(true);
      setStatus('idle');
      setErrorMessage('');

      await apiService.analyzeVideo({
        videoId,
        analysisDimension: analysisDimension.trim(),
      });

      setStatus('success');
      setIsLoading(false);
      
      // Notify parent component to start polling
      onAnalysisStart();
      
    } catch (error) {
      console.error('Analysis error:', error);
      setIsLoading(false);
      setStatus('error');
      setErrorMessage(
        error instanceof Error 
          ? error.message 
          : 'Failed to start analysis. Please try again.'
      );
    }
  };

  const exampleDimensions = [
    'Extract all goal-scoring segments',
    'Find all action scenes',
    'Identify all speaking segments',
    'Extract highlights and key moments',
  ];

  const handleExampleClick = (example: string) => {
    setAnalysisDimension(example);
    setStatus('idle');
    setErrorMessage('');
  };

  return (
    <div className="analysis-form">
      <h2>Analyze Video</h2>
      
      <form onSubmit={handleSubmit}>
        <div className="form-group">
          <label htmlFor="analysisDimension">
            What would you like to extract from the video?
          </label>
          <textarea
            id="analysisDimension"
            value={analysisDimension}
            onChange={(e) => setAnalysisDimension(e.target.value)}
            placeholder="e.g., Extract all goal-scoring segments"
            rows={3}
            disabled={isLoading}
            className="analysis-input"
          />
        </div>

        <div className="examples">
          <p className="examples-label">Examples:</p>
          <div className="example-chips">
            {exampleDimensions.map((example, index) => (
              <button
                key={index}
                type="button"
                className="example-chip"
                onClick={() => handleExampleClick(example)}
                disabled={isLoading}
              >
                {example}
              </button>
            ))}
          </div>
        </div>

        <button 
          type="submit" 
          className="analyze-button"
          disabled={isLoading || !analysisDimension.trim()}
        >
          {isLoading ? 'Starting Analysis...' : 'Start Analysis'}
        </button>
      </form>

      {status === 'success' && (
        <div className="status-message success">
          ✓ Analysis started! Processing your video...
        </div>
      )}

      {status === 'error' && errorMessage && (
        <div className="status-message error">
          <div className="error-content">
            <span>✗ {errorMessage}</span>
          </div>
          <button 
            className="retry-button" 
            onClick={() => {
              setStatus('idle');
              setErrorMessage('');
            }}
          >
            Try Again
          </button>
        </div>
      )}
    </div>
  );
};
