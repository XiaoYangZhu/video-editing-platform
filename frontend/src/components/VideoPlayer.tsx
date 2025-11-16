/**
 * VideoPlayer Component
 * Displays synthesized video with playback controls using Video.js
 */

import React, { useEffect, useRef, useState } from 'react';
import videojs from 'video.js';
import 'video.js/dist/video-js.css';
import '../styles/VideoPlayer.css';

interface VideoPlayerProps {
  videoUrl: string;
  fileName?: string;
}

export const VideoPlayer: React.FC<VideoPlayerProps> = ({ videoUrl, fileName }) => {
  const videoRef = useRef<HTMLVideoElement>(null);
  const playerRef = useRef<any>(null);
  const [error, setError] = useState<string>('');
  const [metadata, setMetadata] = useState<{ duration: string; fileSize: string } | null>(null);

  useEffect(() => {
    if (!videoRef.current) return;

    // Initialize Video.js player
    const player = videojs(videoRef.current, {
      controls: true,
      autoplay: false,
      preload: 'auto',
      fluid: true,
      responsive: true,
      playbackRates: [0.5, 1, 1.5, 2],
      controlBar: {
        volumePanel: {
          inline: false,
        },
      },
    });

    playerRef.current = player;

    // Handle video metadata loaded
    player.on('loadedmetadata', () => {
      const duration = player.duration();
      if (duration && !isNaN(duration)) {
        const formattedDuration = formatDuration(duration);
        setMetadata({
          duration: formattedDuration,
          fileSize: 'N/A', // File size not available from video element
        });
      }
    });

    // Handle errors
    player.on('error', () => {
      const error = player.error();
      setError(error?.message || 'Failed to load video');
    });

    // Cleanup on unmount
    return () => {
      if (playerRef.current) {
        playerRef.current.dispose();
        playerRef.current = null;
      }
    };
  }, []);

  useEffect(() => {
    // Update video source when URL changes
    if (playerRef.current && videoUrl) {
      playerRef.current.src({
        src: videoUrl,
        type: 'video/mp4',
      });
      setError('');
    }
  }, [videoUrl]);

  const formatDuration = (seconds: number): string => {
    const hours = Math.floor(seconds / 3600);
    const minutes = Math.floor((seconds % 3600) / 60);
    const secs = Math.floor(seconds % 60);

    if (hours > 0) {
      return `${hours}:${minutes.toString().padStart(2, '0')}:${secs.toString().padStart(2, '0')}`;
    }
    return `${minutes}:${secs.toString().padStart(2, '0')}`;
  };

  return (
    <div className="video-player">
      <h2>Synthesized Video</h2>
      
      {fileName && (
        <div className="video-info">
          <p className="video-filename">📹 {fileName}</p>
        </div>
      )}

      <div className="video-container">
        <div data-vjs-player>
          <video
            ref={videoRef}
            className="video-js vjs-big-play-centered"
          />
        </div>
      </div>

      {metadata && (
        <div className="video-metadata">
          <div className="metadata-item">
            <span className="metadata-label">Duration:</span>
            <span className="metadata-value">{metadata.duration}</span>
          </div>
        </div>
      )}

      {error && (
        <div className="error-message">
          ✗ {error}
        </div>
      )}
    </div>
  );
};
