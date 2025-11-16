/**
 * Main App Component
 * Entry point for the Video Intelligent Editing Platform frontend
 */

import React from 'react';
import { JobProvider, useJob } from './context/JobContext';
import { ErrorBoundary } from './components/ErrorBoundary';
import { VideoUploader } from './components/VideoUploader';
import { AnalysisForm } from './components/AnalysisForm';
import { ProgressTracker } from './components/ProgressTracker';
import { VideoPlayer } from './components/VideoPlayer';
import './styles/App.css';

const AppContent: React.FC = () => {
  const { jobState, setVideoId, startAnalysis, setVideoComplete, resetJob } = useJob();

  const handleUploadComplete = (videoId: string, fileName: string) => {
    setVideoId(videoId, fileName);
  };

  const handleAnalysisStart = () => {
    startAnalysis();
  };

  const handleVideoComplete = (videoUrl: string) => {
    setVideoComplete(videoUrl);
  };

  const handleNewVideo = () => {
    resetJob();
  };

  return (
    <div className="app">
      <header className="app-header">
        <div className="header-content">
          <h1>Video Intelligent Editing Platform</h1>
          <p className="header-subtitle">
            AI-powered video editing with Amazon Bedrock Nova Pro
          </p>
        </div>
      </header>

      <main className="app-main">
        <div className="container">
          {/* Workflow Section - Shows all steps with current active step highlighted */}
          <div className="workflow-container">
            {/* Step 1: Video Upload */}
            {!jobState.synthesizedVideoUrl && (
              <div className={`workflow-step ${!jobState.videoId ? 'active' : 'completed'}`}>
                {!jobState.videoId ? (
                  <VideoUploader onUploadComplete={handleUploadComplete} />
                ) : (
                  <div className="step-completed-summary">
                    <h3>✓ Video Uploaded</h3>
                    <p>File: {jobState.fileName}</p>
                  </div>
                )}
              </div>
            )}

            {/* Step 2: Analysis Configuration */}
            {jobState.videoId && !jobState.isAnalyzing && !jobState.synthesizedVideoUrl && (
              <div className="workflow-step active">
                <AnalysisForm
                  videoId={jobState.videoId}
                  onAnalysisStart={handleAnalysisStart}
                />
              </div>
            )}

            {/* Step 3: Progress Tracking */}
            {jobState.isAnalyzing && jobState.videoId && !jobState.synthesizedVideoUrl && (
              <div className="workflow-step active">
                <ProgressTracker
                  videoId={jobState.videoId}
                  shouldPoll={true}
                  onComplete={handleVideoComplete}
                />
              </div>
            )}

            {/* Step 4: Video Playback */}
            {jobState.synthesizedVideoUrl && (
              <div className="workflow-step active">
                <VideoPlayer
                  videoUrl={jobState.synthesizedVideoUrl}
                  fileName={jobState.fileName || undefined}
                />
                <div className="action-buttons">
                  <button className="new-video-button" onClick={handleNewVideo}>
                    Process Another Video
                  </button>
                </div>
              </div>
            )}
          </div>
        </div>
      </main>

      <footer className="app-footer">
        <p>Powered by AWS Services: Bedrock Nova Pro, MediaConvert, S3, Lambda</p>
      </footer>
    </div>
  );
};

function App() {
  return (
    <ErrorBoundary>
      <JobProvider>
        <AppContent />
      </JobProvider>
    </ErrorBoundary>
  );
}

export default App;
