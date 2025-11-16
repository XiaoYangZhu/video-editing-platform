# Video Segments List UI Update

## Changes Made

Updated the frontend to properly display video segments returned from Amazon Bedrock Nova Pro analysis.

## Problem

The UI was showing "No segments found matching the analysis criteria" even when Bedrock returned many segments. This was because:

1. **Format Mismatch**: Bedrock returns timestamps in MM:SS format (e.g., "05:24")
2. **Storage Format**: The analyze Lambda converts these to seconds (e.g., 324) for MediaConvert
3. **Display Issue**: The UI expected HH:MM:SS format and couldn't parse seconds format

## Solution

### 1. Updated VideoSegment Type

Modified `frontend/src/types/index.ts` to accept both formats:

```typescript
export interface VideoSegment {
  start: string | number;  // Can be seconds (number) or HH:MM:SS format (string)
  end: string | number;    // Can be seconds (number) or HH:MM:SS format (string)
  description: string;
}
```

### 2. Enhanced Time Formatting

Updated `AnalysisResults.tsx` to handle both seconds and HH:MM:SS formats:

```typescript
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
  // ... existing code
};
```

### 3. Updated Duration Calculation

Enhanced `calculateDuration` to handle both formats:

```typescript
const calculateDuration = (start: string | number, end: string | number): string => {
  // Convert both formats to seconds
  // Calculate duration
  // Format as "Xm Ys" or "Xs"
};
```

## UI Display

The segments list now shows:

```
Analysis Results
Searched for: "a girl is laying on the bed"
Found X segments matching your criteria

#1  0:00 - 0:06  (6s)
    a girl is laying on the bed

#2  0:10 - 0:11  (1s)
    a girl is laying on the bed

#3  0:14 - 0:15  (1s)
    a girl is laying on the bed

... (more segments)
```

## Example Data Flow

1. **Bedrock Returns**:
   ```json
   {
     "start": "00:06",
     "end": "00:10",
     "description": "a girl is laying on the bed"
   }
   ```

2. **Lambda Converts to Seconds**:
   ```json
   {
     "start": "6",
     "end": "10",
     "description": "a girl is laying on the bed"
   }
   ```

3. **UI Displays**:
   - Time: `0:06 - 0:10`
   - Duration: `(4s)`
   - Description: "a girl is laying on the bed"

## Deployment

```bash
# Build frontend
cd video-editing-platform/frontend
npm run build

# Deploy to S3
aws s3 sync build/ s3://video-editing-platform-frontend-993602015689-dev --delete --region us-west-2

# Invalidate CloudFront cache
aws cloudfront create-invalidation --distribution-id EWMUHQ5HBH3JL --paths "/*" --region us-west-2
```

## Testing

1. Upload a video
2. Enter analysis criteria (e.g., "a girl is laying on the bed")
3. Wait for analysis to complete (2-5 minutes)
4. Segments list should appear below the "Analysis" step
5. Each segment shows:
   - Segment number
   - Time range (MM:SS format)
   - Duration
   - Description from Bedrock

## Benefits

- ✅ Displays all segments returned by Bedrock Nova Pro
- ✅ Handles both seconds and HH:MM:SS timestamp formats
- ✅ Shows clear time ranges and durations
- ✅ Provides visual feedback of analysis results
- ✅ Helps users understand what segments will be extracted

## Files Modified

1. `frontend/src/types/index.ts` - Updated VideoSegment interface
2. `frontend/src/components/AnalysisResults.tsx` - Enhanced time formatting
3. Frontend rebuilt and deployed to S3
4. CloudFront cache invalidated

## Next Steps

The segments list is now fully functional and will display all video segments identified by Bedrock Nova Pro after the analysis phase completes.
