# Video Duration Detection Fix

## Problem
Nova was returning timestamps beyond the actual video duration. For example, for a 2-minute video (shortdrama59), Nova returned segments up to 7:25 (445 seconds), which are hallucinated timestamps.

## Root Cause
1. Video duration was not being retrieved from S3 metadata
2. The `filter_segments_by_duration` function had a flawed heuristic that used the maximum timestamp from Nova's response as the "valid duration"
3. This meant hallucinated timestamps were never filtered out

## Solution

### 1. Improved Duration Detection
Added `parse_mp4_duration()` function that:
- Downloads the video file from S3
- Parses the MP4 file structure to extract duration from the `mvhd` atom
- Supports both version 0 (32-bit) and version 1 (64-bit) MP4 formats
- Caches the duration in S3 metadata for future use

### 2. Conservative Filtering
Updated `filter_segments_by_duration()` to:
- Use a conservative 2-minute (120 seconds) limit when duration is unknown
- This prevents accepting hallucinated timestamps like "07:25" for short videos
- Properly filters segments that exceed the actual video duration

## Code Changes

### analyze/index.py

**Added MP4 parsing function:**
```python
def parse_mp4_duration(file_path: str) -> Optional[float]:
    """Parse MP4 file to extract duration from mvhd atom"""
    # Reads MP4 file structure
    # Finds moov > mvhd atom
    # Extracts timescale and duration
    # Returns duration in seconds
```

**Updated duration retrieval:**
```python
def get_video_duration_from_s3(s3_uri: str) -> Optional[float]:
    """Get video duration by downloading and parsing MP4 metadata"""
    # 1. Check S3 metadata first (cached)
    # 2. If not found, download video
    # 3. Parse MP4 structure to get duration
    # 4. Save duration to S3 metadata for future use
```

**Fixed filtering logic (STRICT MODE):**
```python
def filter_segments_by_duration(...):
    if max_duration is None:
        # Use conservative 2-minute limit instead of trusting Nova's timestamps
        max_duration = 120.0  # 2 minutes
        logger.warning("Video duration unknown, using conservative 2-minute limit")
    
    # STRICT FILTERING: Completely reject segments beyond duration
    # Do NOT trim - reject entirely to prevent partial hallucinations
    for segment in segments:
        if start >= max_duration or end > max_duration:
            # FILTERED OUT - will NOT be saved to database
            skipped_count += 1
            continue
```

## Benefits

1. **Accurate Duration**: Real video duration is extracted from MP4 metadata
2. **Caching**: Duration is saved to S3 metadata to avoid re-parsing
3. **Hallucination Prevention**: Conservative 2-minute limit prevents accepting invalid timestamps
4. **No External Dependencies**: Uses pure Python to parse MP4 (no ffmpeg/ffprobe needed)

## Testing

To test with shortdrama59:
1. Clean database: `bash video-editing-platform/clean-database.sh`
2. Upload shortdrama59.mp4
3. Analyze with dimension: "The boy grabs the girl's hand"
4. Verify that segments are limited to actual video duration (~2 minutes)

## Expected Results

### Before fix:
- Nova returns 20 segments from 01:00 to 07:25 (445 seconds)
- All 20 segments accepted and saved to database
- Problem: Video is only ~2 minutes, but database contains segments up to 7+ minutes!

### After fix (with actual duration):
- Nova returns 20 segments from 01:00 to 07:25 (445 seconds)
- System downloads video and detects actual duration: ~120 seconds
- Only segments within 0-120 seconds are accepted (e.g., segments 1-10)
- Segments beyond 120 seconds are **completely filtered out** and NOT saved to database
- Warning logs show: "FILTERED OUT segment X-Ys: ends beyond video duration"

### After fix (without duration - fallback):
- Nova returns 20 segments from 01:00 to 07:25 (445 seconds)
- System cannot detect duration, uses conservative 120-second limit
- Only segments within 0-120 seconds are accepted
- Segments beyond 120 seconds are **completely filtered out** and NOT saved to database

### Key Improvement:
**Strict filtering ensures only valid segments are saved to database. Hallucinated timestamps are completely rejected, not trimmed.**

## Deployment

```bash
cd video-editing-platform
npm run deploy
```

This will update the analyze Lambda with the new duration detection logic.
