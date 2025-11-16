# Async Bedrock Analysis with Polling Implementation

## Overview
Implemented asynchronous Bedrock Nova analysis with UI polling mechanism. The frontend polls the `/analyze` endpoint every 5 seconds during the analysis phase, and the lambda manages the Bedrock async job lifecycle.

## Architecture Flow

### 1. Initial Analysis Request
```
User clicks "Start Analysis"
  ↓
Frontend calls POST /analyze (once)
  ↓
Analyze Lambda:
  - Checks DB: analysis status
  - If not completed: Creates Bedrock async job
  - Stores job ID in DB
  - Returns: status='processing'
```

### 2. Polling Phase (Every 5 seconds)
```
Frontend polls POST /analyze every 5s
  ↓
Analyze Lambda:
  - Checks DB: analysis status
  - If completed: Returns results immediately
  - If job ID exists: Queries Bedrock job status
  - If job completed: 
      * Reads results from S3
      * Parses segments
      * Updates DB with results
      * Triggers Extract Lambda
      * Returns: status='completed' with segments
  - If job in progress: Returns: status='processing'
```

### 3. Status Monitoring
```
Frontend also polls GET /status/{videoId} every 2s
  ↓
Status Lambda:
  - Reads current status from DB
  - Returns all phase statuses
  - Generates signed URLs for videos
```

## Implementation Details

### Backend Changes

#### 1. Analyze Lambda (`lambda/analyze/index.py`)

**New Functions:**

```python
def start_bedrock_async_job(s3_uri: str, analysis_dimension: str) -> str:
    """
    Start async Bedrock Nova Pro model invocation job
    Returns: Bedrock invocation ARN (job ID)
    """
    response = bedrock_runtime.start_async_invoke(
        modelId=BEDROCK_MODEL_ID,
        modelInput=request_body,
        outputDataConfig={
            's3OutputDataConfig': {
                's3Uri': f"s3://{VIDEO_BUCKET}/bedrock-output/"
            }
        }
    )
    return response['invocationArn']

def get_bedrock_async_job_status(invocation_arn: str) -> Dict[str, Any]:
    """
    Get status of Bedrock async model invocation job
    Returns: Dict with status and output location if completed
    """
    response = bedrock_runtime.get_async_invoke(
        invocationArn=invocation_arn
    )
    return {
        'status': response['status'],
        'outputS3Uri': response.get('outputDataConfig', {}).get('s3OutputDataConfig', {}).get('s3Uri')
    }

def read_bedrock_output_from_s3(s3_uri: str) -> Dict[str, Any]:
    """
    Read Bedrock async job output from S3
    Returns: Parsed Bedrock response
    """
    # Parse S3 URI and read output file
    # Return parsed JSON response
```

**Handler Logic:**

```python
def handler(event, context):
    # STEP 1: Check if analysis already completed
    if current_analysis_status == 'completed':
        return results immediately
    
    # STEP 2: Check if Bedrock job ID exists
    bedrock_job_id = video_record.get('bedrockJobId')
    
    if not bedrock_job_id:
        # STEP 3: Create new Bedrock async job
        bedrock_job_id = start_bedrock_async_job(s3_uri, analysis_dimension)
        update_analysis_status(video_id, 'processing', bedrock_job_id=bedrock_job_id)
        return {'status': 'processing', 'message': 'Job created'}
    
    # STEP 4: Query Bedrock job status
    job_status = get_bedrock_async_job_status(bedrock_job_id)
    
    if job_status['status'] == 'Completed':
        # STEP 5: Process results
        bedrock_output = read_bedrock_output_from_s3(job_status['outputS3Uri'])
        segments = parse_bedrock_response(bedrock_output)
        update_analysis_status(video_id, 'completed', analysis_result=segments)
        invoke_extract_lambda(video_id, segments)
        return {'status': 'completed', 'analysisResult': segments}
    
    elif job_status['status'] == 'Failed':
        update_analysis_status(video_id, 'failed', error=job_status['failureMessage'])
        return {'status': 'failed', 'error': job_status['failureMessage']}
    
    else:
        # Job still in progress
        return {'status': 'processing', 'message': f'Bedrock status: {job_status["status"]}'}
```

#### 2. DynamoDB Schema Update

**New Field:**
- `bedrockJobId` (String): Stores the Bedrock invocation ARN for tracking async jobs

### Frontend Changes

#### 1. ProgressTracker Component (`frontend/src/components/ProgressTracker.tsx`)

**Updated Polling Logic:**

```typescript
const pollStatus = async () => {
  try {
    const status = await apiService.getJobStatus(videoId);
    
    // During analysis phase, call analyze endpoint to check/update status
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
        setJobStatus(status);
      }
    } else {
      setJobStatus(status);
    }
    
    // Check for completion
    if (status.synthesisStatus === 'completed' && status.synthesizedVideoUrl) {
      onComplete(status.synthesizedVideoUrl);
      clearInterval(intervalId);
    }
  } catch (err) {
    // Error handling
  }
};

// Use 5-second interval during analysis, 2-second otherwise
const pollingInterval = jobStatus?.analysisStatus === 'processing' 
  ? 5000  // 5 seconds for analysis phase
  : 2000; // 2 seconds for other phases

intervalId = setInterval(pollStatus, pollingInterval);
```

## Bedrock Async API Usage

### Start Async Job
```python
response = bedrock_runtime.start_async_invoke(
    modelId='us.amazon.nova-pro-v1:0',
    modelInput={
        "messages": [...],
        "inferenceConfig": {...}
    },
    outputDataConfig={
        's3OutputDataConfig': {
            's3Uri': 's3://bucket/bedrock-output/'
        }
    }
)
invocation_arn = response['invocationArn']
```

### Check Job Status
```python
response = bedrock_runtime.get_async_invoke(
    invocationArn='arn:aws:bedrock:...'
)
status = response['status']  # Submitted, InProgress, Completed, Failed
```

### Read Results
```python
# When status == 'Completed'
output_s3_uri = response['outputDataConfig']['s3OutputDataConfig']['s3Uri']
# Read JSON output from S3
# Parse and process segments
```

## Polling Intervals

| Phase | Endpoint | Interval | Purpose |
|-------|----------|----------|---------|
| Analysis | POST /analyze | 5 seconds | Check/update Bedrock job status |
| Other phases | GET /status/{videoId} | 2 seconds | Monitor extraction/synthesis progress |

## Benefits

1. **No Lambda Timeout**: Bedrock async jobs can run for hours without Lambda timeout
2. **Efficient Polling**: Frontend only polls during active processing
3. **Stateless Lambda**: Each invocation is independent, no state management
4. **Scalable**: Multiple videos can be analyzed concurrently
5. **Resilient**: Handles transient errors gracefully

## Error Handling

### Lambda Side
- **Bedrock API errors**: Logged and returned to frontend
- **S3 read errors**: Logged and marked as failed
- **DynamoDB errors**: Logged and returned as 500 error

### Frontend Side
- **Network errors**: Retry with exponential backoff
- **Consecutive failures**: Stop polling after 5 failures
- **User notification**: Display error messages in UI

## Database Fields

### VideoJobs Table
```
{
  "videoId": "uuid",
  "fileName": "video.mp4",
  "uploadStatus": "completed",
  "analysisStatus": "processing|completed|failed",
  "analysisDimension": "Extract all goal-scoring segments",
  "bedrockJobId": "arn:aws:bedrock:us-west-2:...:model-invocation-job/...",
  "analysisResult": [
    {
      "start": "00:01:23",
      "end": "00:01:45",
      "description": "Goal scored"
    }
  ],
  "extractionStatus": "pending",
  "synthesisStatus": "pending",
  "createdAt": "2025-11-15T...",
  "updatedAt": "2025-11-15T..."
}
```

## API Endpoints

### POST /analyze
**Request:**
```json
{
  "videoId": "uuid",
  "analysisDimension": "Extract all goal-scoring segments"
}
```

**Response (Job Created):**
```json
{
  "videoId": "uuid",
  "status": "processing",
  "message": "Analysis job created. Poll for status updates.",
  "bedrockJobId": "arn:aws:bedrock:..."
}
```

**Response (Job In Progress):**
```json
{
  "videoId": "uuid",
  "status": "processing",
  "message": "Analysis in progress. Bedrock status: InProgress",
  "bedrockJobId": "arn:aws:bedrock:..."
}
```

**Response (Job Completed):**
```json
{
  "videoId": "uuid",
  "status": "completed",
  "analysisResult": [
    {
      "start": "00:01:23",
      "end": "00:01:45",
      "description": "Goal scored"
    }
  ],
  "analysisDimension": "Extract all goal-scoring segments"
}
```

### GET /status/{videoId}
**Response:**
```json
{
  "videoId": "uuid",
  "fileName": "video.mp4",
  "uploadStatus": "completed",
  "analysisStatus": "completed",
  "analysisDimension": "Extract all goal-scoring segments",
  "analysisResult": [...],
  "extractionStatus": "processing",
  "extractionProgress": 50,
  "synthesisStatus": "pending",
  "synthesisProgress": 0,
  "synthesizedVideoUrl": null,
  "error": null
}
```

## Testing

### Manual Testing
1. Upload a video
2. Start analysis with a dimension
3. Observe frontend polling every 5 seconds
4. Check CloudWatch logs for Bedrock API calls
5. Verify results appear when job completes

### Monitoring
- **CloudWatch Logs**: Check Lambda execution logs
- **DynamoDB**: Verify bedrockJobId is stored
- **S3**: Check bedrock-output/ folder for results
- **Frontend Console**: Monitor API calls and responses

## Next Steps

1. Deploy updated analyze lambda
2. Test with sample video
3. Monitor Bedrock async job execution
4. Verify frontend polling behavior
5. Check extraction/synthesis triggers correctly
