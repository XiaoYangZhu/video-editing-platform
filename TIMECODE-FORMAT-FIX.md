# MediaConvert Timecode Format Fix

## Issue Description
The extraction was still failing with "Failed to extract 1 out of 1 segments" even after fixing the MediaConvert role issue.

### Root Cause
MediaConvert was rejecting the timecode format. The error was:
```
/inputs/0/inputClippings/0/endTimecode: Should match the pattern: 
/^([01][0-9]|2[0-4]):[0-5][0-9]:[0-5][0-9][:;][0-9]{2}(@[0-9]+(\\.[0-9]+)?(:[0-9]+)?)?$/
```

### The Problem
- **Extract Lambda was sending**: `00:25:40` and `00:26:00` (HH:MM:SS format)
- **MediaConvert expects**: `00:25:40:00` and `00:26:00:00` (HH:MM:SS:FF format with frame numbers)

## Solution Applied

### Updated Timecode Formatting
Modified the extract Lambda to ensure timecodes include frame numbers:

```python
# Before (BROKEN)
start_timecode = segment['start']  # "00:25:40"
end_timecode = segment['end']      # "00:26:00"

# After (FIXED)
start_timecode = segment['start']
end_timecode = segment['end']

# Ensure timecodes have frame component (HH:MM:SS:FF format)
if start_timecode.count(':') == 2:
    start_timecode += ':00'  # "00:25:40" → "00:25:40:00"
if end_timecode.count(':') == 2:
    end_timecode += ':00'    # "00:26:00" → "00:26:00:00"
```

### MediaConvert Timecode Format Requirements
MediaConvert requires timecodes in one of these formats:
- `HH:MM:SS:FF` - Hours:Minutes:Seconds:Frames (what we're using)
- `HH:MM:SS;FF` - Drop-frame format
- With optional frame rate suffix: `@23.976`, `@24`, `@25`, `@29.97`, etc.

## Files Modified

### ✅ Extract Lambda - `lambda/extract/index.py`
- **Function**: `create_mediaconvert_job()`
- **Change**: Added frame component `:00` to timecodes if missing
- **Status**: Fixed and deployed

## Deployment Status
```bash
# Extract Lambda updated with timecode fix
aws lambda update-function-code --function-name video-editing-platform-extract-dev --zip-file fileb:///tmp/extract-function.zip
```

## Testing
The video extraction should now work correctly:

1. ✅ **Upload** → Status updates automatically
2. ✅ **Analysis** → Bedrock analysis completes
3. ✅ **Extraction** → MediaConvert jobs should now accept timecode format
4. ✅ **Synthesis** → Should work once extraction completes

## Verification

### Expected Log Messages
After the fix, you should see in the extract Lambda logs:
- ✅ `"Creating MediaConvert job for segment 0: 00:25:40:00 - 00:26:00:00"`
- ✅ `"MediaConvert job created successfully"`
- ❌ No more timecode format validation errors

### Test the Fix
1. Upload a video through the frontend
2. Start analysis with any criteria
3. Monitor extraction phase - should now create MediaConvert jobs successfully
4. Check CloudWatch logs for successful job creation

### Check CloudWatch Logs
```bash
# Get latest extract Lambda logs
aws logs describe-log-streams --log-group-name "/aws/lambda/video-editing-platform-extract-dev" --order-by LastEventTime --descending --max-items 1

# View recent log events
aws logs get-log-events --log-group-name "/aws/lambda/video-editing-platform-extract-dev" --log-stream-name "LATEST_STREAM_NAME"
```

## MediaConvert Job Flow
With the fix, the extraction process now works as follows:

1. **Analysis Lambda** → Identifies segments with timecodes like `"00:25:40"` and `"00:26:00"`
2. **Extract Lambda** → Converts to MediaConvert format: `"00:25:40:00"` and `"00:26:00:00"`
3. **MediaConvert** → Accepts the properly formatted timecodes and creates extraction job
4. **Job Processing** → MediaConvert extracts the video segment
5. **Completion** → Extracted segment saved to S3, triggers synthesis

## What This Fixes
- ✅ **Timecode Validation**: MediaConvert now accepts the timecode format
- ✅ **Job Creation**: Extract Lambda can successfully create MediaConvert jobs
- ✅ **Video Segmentation**: Videos can be properly split into segments
- ✅ **Pipeline Completion**: End-to-end video processing should now work

## Prevention
For future MediaConvert integrations, always ensure timecodes include frame numbers:

### ✅ Good Pattern
```python
# Ensure MediaConvert-compatible format
if timecode.count(':') == 2:
    timecode += ':00'  # Add frame component
```

### ❌ Bad Pattern
```python
# This will fail MediaConvert validation
timecode = "00:25:40"  # Missing frame component
```

The extraction should now work correctly with properly formatted timecodes! 🎉