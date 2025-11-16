/**
 * JobContext
 * Provides global state management for video processing jobs
 */

import React, { createContext, useContext, useState, ReactNode } from 'react';

interface JobState {
  videoId: string | null;
  fileName: string | null;
  isAnalyzing: boolean;
  synthesizedVideoUrl: string | null;
}

interface JobContextType {
  jobState: JobState;
  setVideoId: (videoId: string, fileName: string) => void;
  startAnalysis: () => void;
  setVideoComplete: (videoUrl: string) => void;
  resetJob: () => void;
}

const JobContext = createContext<JobContextType | undefined>(undefined);

export const useJob = () => {
  const context = useContext(JobContext);
  if (!context) {
    throw new Error('useJob must be used within a JobProvider');
  }
  return context;
};

interface JobProviderProps {
  children: ReactNode;
}

export const JobProvider: React.FC<JobProviderProps> = ({ children }) => {
  const [jobState, setJobState] = useState<JobState>({
    videoId: null,
    fileName: null,
    isAnalyzing: false,
    synthesizedVideoUrl: null,
  });

  const setVideoId = (videoId: string, fileName: string) => {
    setJobState((prev) => ({
      ...prev,
      videoId,
      fileName,
    }));
  };

  const startAnalysis = () => {
    setJobState((prev) => ({
      ...prev,
      isAnalyzing: true,
    }));
  };

  const setVideoComplete = (videoUrl: string) => {
    setJobState((prev) => ({
      ...prev,
      synthesizedVideoUrl: videoUrl,
    }));
  };

  const resetJob = () => {
    setJobState({
      videoId: null,
      fileName: null,
      isAnalyzing: false,
      synthesizedVideoUrl: null,
    });
  };

  return (
    <JobContext.Provider
      value={{
        jobState,
        setVideoId,
        startAnalysis,
        setVideoComplete,
        resetJob,
      }}
    >
      {children}
    </JobContext.Provider>
  );
};
