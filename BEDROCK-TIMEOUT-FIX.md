# Bedrock Video Analysis Timeout Fix

## Problem Summary

The video analysis was failing due to multiple timeout issues:

1. **API Gateway Timeout (30 seconds)** - Bedrock video analysis takes 2-5 minutes
2. **Boto3 Read Timeout (60 seconds)** - Default boto3 client timeout was too short for video analysis
3. **Timestamp Parsing Issue** - Bedrock returns MM:SS format, but segments weren't being saved

## Root Causes

### Issue 1: API Gateway Timeout
- API Gateway has a hard 30-second timeout limit
- Bedrock Nova Pro video analysis takes 2-5 minutes
- Synchronous calls would timeout before Bedrock completed

### Issue 2: Boto3 Read Timeout  
- Default boto3 read timeout is 60 seconds
- Bedrock video analysis takes much longer (2-5 minutes)
- Error: `ReadTimeoutError: Read timeout on endpoint URL`
- Lambda logs showed: "Duration: 312185.53 ms" (5+ minutes) before timeout

### Issue 3: Timestamp Format
- Bedrock returns timestamps in MM:SS format (e.g., "05:24" = 5 minutes 24 seconds)
- Code was correctly parsing MM:SS to seconds
- But segments weren't being validated/saved properly

## Solutions Implemented

### Solution 1: Async/Polling Pattern

Implemented Lambda self-invocation pattern:

```python
# Initial API request
def handler(event, context):
    if event.get('background') == True:
        # Background processing - runs Bedrock analysis
        process_video_in_background(...)
        return {'statusCode': 200}
    
    # Check if already completed
    if status == 'completed':
        return results immediately
    
    # Check if processing
    if status == 'processing':
        return {'statusCode': 202, 'status': 'processing'}
    
    # Start new analysis
    update_status('processing')
    lambda_client.invoke(
        FunctionName=context.function_name,
        InvocationType='Event',  # Async
        Payload={'background': True, ...}
    )
    return {'statusCode': 202, 'status': 'processing'}
```

**Benefits:**
- Initial request returns in < 1 second (no API Gateway timeout)
- Background Lambda can run for up to 15 minutes
- Frontend polls every 5 seconds for status updates
- Scalable - multiple videos can be analyzed concurrently

### Solution 2: Extended Boto3 Timeout

Configured Bedrock client with extended timeout:

```python
from botocore.config import Config

bedrock_config = Config(
    read_timeout=600,  # 10 minutes for video analysis
    connect_timeout=10,
    retries={'max_attempts': 3}
)

bedrock_runtime = boto3.client(
    'bedrock-runtime', 
    region_name='us-west-2', 
    config=bedrock_config
)
```

**Why 10 minutes:**
- Bedrock video analysis typically takes 2-5 minutes
- 10 minutes provides buffer for longer videos or throttling retries
- Lambda max timeout is 15 minutes, so 10 minutes is safe

### Solution 3: Improved Timestamp Parsing

Enhanced timestamp parsing with better logging:

```python
def parse_timestamp(timestamp_str: str) -> Optional[str]:
    # Try MM:SS format first (most common from Bedrock)
    pattern_mmss = r'^(\d{1,2}):(\d{2})$'
    match = re.match(pattern_mmss, timestamp_str)
    
    if match:
        minutes, seconds = match.groups()
        minutes = int(minutes)
        seconds = int(seconds)
        
        if seconds >= 60:
            logger.warning(f"Invalid seconds: {seconds}")
            return None
        
        total_seconds = minutes * 60 + seconds
        logger.debug(f"Parsed {timestamp_str} -> {total_seconds}s")
        return str(total_seconds)
    
    # Also handles HH:MM:SS format...
```

## Testing Results

### Before Fix:
- ❌ API Gateway 502 Bad Gateway after 30 seconds
- ❌ Lambda timeout after 5 minutes: `ReadTimeoutError`
- ❌ No segments saved even when Bedrock returned results

### After Fix:
- ✅ Initial request returns 202 in < 1 second
- ✅ Background Lambda completes Bedrock analysis (2-5 minutes)
- ✅ Frontend polls successfully without timeout
- ✅ Segments parsed and saved correctly
- ✅ Analysis completes and shows results in UI

## Deployment

```bash
# Package Lambda
cd video-editing-platform/lambda/analyze
zip -r ../analyze.zip index.py shared/ -x "*.pyc" -x "*__pycache__/*" -x "*.zip"

# Deploy
aws lambda update-function-code \
  --function-name video-editing-platform-analysis-dev \
  --zip-file fileb://video-editing-platform/lambda/analyze.zip \
  --region us-west-2
```

## Monitoring

Check CloudWatch Logs for:

1. **Initial Request:**
   ```
   "Starting new analysis for video_id=..."
   "Started background processing for video_id=..."
   ```

2. **Background Processing:**
   ```
   "Background invocation detected for video_id=..."
   "Invoking Bedrock Nova Pro (attempt 1/5)"
   ```

3. **Completion:**
   ```
   "Bedrock invocation successful"
   "Parsed X valid segments from Bedrock response"
   "Background processing completed with X segments"
   ```

4. **Polling:**
   ```
   "Analysis still processing for video_id=..."
   "Analysis already completed for video_id=..."
   ```

## Status Codes

- **202 Accepted**: Analysis started or still processing (polling response)
- **200 OK**: Analysis completed, results included
- **400 Bad Request**: Invalid request
- **404 Not Found**: Video not found
- **500 Internal Server Error**: Analysis failed

## Architecture Flow

```
User uploads video
    ↓
Frontend calls /analyze
    ↓
Lambda (< 1s):
  - Updates DB: status = "processing"
  - Invokes self asynchronously
  - Returns 202 "processing"
    ↓
Frontend polls every 5s
    ↓
Background Lambda (2-5 min):
  - Calls Bedrock Nova Pro
  - Parses segments
  - Updates DB: status = "completed"
  - Triggers extract Lambda
    ↓
Next poll returns 200 with results
    ↓
Frontend displays segments
```

## Key Learnings

1. **API Gateway has hard 30s timeout** - Cannot be increased, must use async pattern
2. **Boto3 default timeout is 60s** - Must be explicitly configured for long operations
3. **Lambda self-invocation** - Effective pattern for long-running tasks
4. **Bedrock video analysis** - Takes 2-5 minutes, returns MM:SS timestamps
5. **DynamoDB for state** - Essential for async polling pattern

## Future Improvements

1. **Progress Updates**: Store Bedrock streaming progress in DynamoDB
2. **Retry Logic**: Implement exponential backoff for Bedrock throttling
3. **Batch Processing**: Queue multiple videos for sequential processing
4. **Cost Optimization**: Use Step Functions for complex workflows
5. **Monitoring**: Add CloudWatch metrics for analysis duration and success rate
