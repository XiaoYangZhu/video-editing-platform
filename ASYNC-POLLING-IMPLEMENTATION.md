# Async/Polling Implementation for Video Analysis

## Problem
Bedrock Nova Pro video analysis takes several minutes (typically 2-5 minutes), but API Gateway has a hard 30-second timeout limit. This causes "Bad Gateway" errors when the Lambda function doesn't return within 30 seconds.

## Solution: Async/Polling Pattern

The Lambda function now uses **self-invocation** to handle long-running Bedrock analysis:

### Flow

1. **Initial Request** (from frontend)
   - Lambda receives analysis request
   - Updates DynamoDB status to "processing"
   - Invokes itself asynchronously (Event invocation type)
   - Returns immediately with HTTP 202 and status "processing"
   - **Response time: < 1 second**

2. **Background Processing** (async Lambda invocation)
   - Lambda detects it's a background invocation
   - Calls Bedrock Nova Pro synchronously (takes 2-5 minutes)
   - Parses results and updates DynamoDB with "completed" status
   - Triggers extract Lambda if segments found
   - **Duration: 2-5 minutes**

3. **Polling Requests** (from frontend every 5 seconds)
   - Lambda checks DynamoDB for current status
   - Returns current status immediately
   - **Response time: < 1 second**

4. **Completion**
   - When status is "completed", returns analysis results
   - Frontend stops polling and displays results

## Code Changes

### Lambda Handler Logic

```python
def handler(event, context):
    # Check if this is a background invocation
    if event.get('background') == True:
        # Run Bedrock analysis (takes minutes)
        process_video_in_background(...)
        return {'statusCode': 200}
    
    # Check current status in DynamoDB
    video_record = get_video_from_dynamodb(video_id)
    
    # If completed, return results immediately
    if video_record['analysisStatus'] == 'completed':
        return {
            'statusCode': 200,
            'body': json.dumps({
                'status': 'completed',
                'analysisResult': video_record['analysisResult']
            })
        }
    
    # If processing, return current status (polling response)
    if video_record['analysisStatus'] == 'processing':
        return {
            'statusCode': 202,
            'body': json.dumps({'status': 'processing'})
        }
    
    # No analysis started - start background processing
    update_analysis_status(video_id, 'processing')
    
    # Invoke self asynchronously
    lambda_client.invoke(
        FunctionName=context.function_name,
        InvocationType='Event',  # Async
        Payload=json.dumps({
            'background': True,
            'videoId': video_id,
            'analysisDimension': analysis_dimension,
            's3Uri': s3_uri
        })
    )
    
    return {
        'statusCode': 202,
        'body': json.dumps({'status': 'processing'})
    }
```

### Frontend Polling (ProgressTracker.tsx)

The frontend already has polling logic that calls the analyze endpoint every 5 seconds during the "analyzing" phase.

## Benefits

1. **No API Gateway Timeout**: Initial request returns in < 1 second
2. **No Lambda Timeout**: Background invocation can run for up to 15 minutes
3. **Real-time Status**: Frontend gets immediate status updates
4. **Scalable**: Multiple videos can be analyzed concurrently
5. **Resilient**: If frontend disconnects, analysis continues in background

## IAM Permissions

The Lambda role needs permission to invoke itself:

```json
{
  "Effect": "Allow",
  "Action": "lambda:InvokeFunction",
  "Resource": "arn:aws:lambda:us-west-2:ACCOUNT:function:video-editing-platform-analysis-dev"
}
```

This has been added as the `SelfInvokePolicy`.

## Testing

Use the test script:

```bash
chmod +x video-editing-platform/test-async-polling.sh
./video-editing-platform/test-async-polling.sh
```

Or test manually:

1. Upload a video
2. Call analyze endpoint - should return 202 immediately
3. Poll analyze endpoint every 5 seconds
4. After 2-5 minutes, should return 200 with results

## Monitoring

Check CloudWatch Logs for:
- Initial request: "Starting new analysis for video_id=..."
- Background invocation: "Background invocation detected for video_id=..."
- Bedrock call: "Invoking Bedrock Nova Pro..."
- Completion: "Background processing completed with X segments..."

## Deployment

```bash
# Package Lambda
cd video-editing-platform/lambda/analyze
zip -r ../analyze.zip . -x "*.pyc" -x "__pycache__/*"

# Deploy
aws lambda update-function-code \
  --function-name video-editing-platform-analysis-dev \
  --zip-file fileb://video-editing-platform/lambda/analyze.zip \
  --region us-west-2
```

## Status Codes

- **202 Accepted**: Analysis started or still processing
- **200 OK**: Analysis completed, results included
- **400 Bad Request**: Invalid request
- **404 Not Found**: Video not found
- **500 Internal Server Error**: Analysis failed
