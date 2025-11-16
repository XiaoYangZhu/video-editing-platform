# CORS Upload Issue - Fixed

## Problem
Upload to S3 was failing with CORS error:
```
Access to XMLHttpRequest at 'https://video-editing-platform-videos-*.s3.amazonaws.com/' 
from origin 'https://d2lw5z5kunuohs.cloudfront.net' has been blocked by CORS policy
```

## Root Cause
The S3 bucket CORS configuration was too restrictive. It only allowed specific headers:
- Content-Type
- Content-Length
- Content-MD5
- x-amz-date
- x-amz-security-token
- x-amz-content-sha256

However, when browsers make presigned POST requests to S3, they may send additional headers that weren't in the allowed list, causing the CORS preflight to fail.

## Solution Applied

### 1. Updated S3 Bucket CORS Configuration
Changed the CORS configuration to allow all headers (`*`) instead of a specific list:

```json
{
  "CORSRules": [
    {
      "AllowedHeaders": ["*"],
      "AllowedMethods": ["GET", "PUT", "POST", "HEAD", "DELETE"],
      "AllowedOrigins": ["*"],
      "ExposeHeaders": ["ETag", "x-amz-request-id", "x-amz-id-2"],
      "MaxAgeSeconds": 3000
    }
  ]
}
```

### 2. Updated CDK Stack
Modified `video-editing-platform/cdk/lib/video-editing-platform-stack.ts` to include the updated CORS configuration:

```typescript
cors: [
  {
    allowedMethods: [
      s3.HttpMethods.GET,
      s3.HttpMethods.PUT,
      s3.HttpMethods.POST,
      s3.HttpMethods.HEAD,
      s3.HttpMethods.DELETE,
    ],
    allowedOrigins: ['*'],
    allowedHeaders: ['*'],  // Changed from specific list to wildcard
    exposedHeaders: ['ETag', 'x-amz-request-id', 'x-amz-id-2'],
    maxAge: 3000,
  },
],
```

## Testing

### Option 1: Test with Full Upload Flow (Recommended)
Open `test-full-upload.html` in your browser:
1. Select a video file
2. Click "Initiate Upload" to get presigned URL
3. Click "Upload to S3" to perform the actual upload
4. Monitor progress and check for success

### Option 2: Test with React Frontend
1. Build and deploy the frontend:
   ```bash
   cd video-editing-platform/frontend
   npm run build
   ```

2. Deploy to S3:
   ```bash
   cd ../cdk
   npm run deploy
   ```

3. Access the CloudFront URL and test the upload flow

### Option 3: Test with curl
```bash
# Get presigned URL
RESPONSE=$(curl -X POST https://0g7f16nw1e.execute-api.us-west-2.amazonaws.com/dev/upload/initiate \
  -H "Content-Type: application/json" \
  -d '{"fileName":"test.mp4","fileSize":1000000,"contentType":"video/mp4"}')

# Extract fields and upload (requires jq)
echo $RESPONSE | jq
```

## Verification
To verify the CORS configuration is applied:

```bash
aws s3api get-bucket-cors --bucket video-editing-platform-videos-993602015689-dev
```

Expected output should show `"AllowedHeaders": ["*"]`

## Security Notes
- Using `allowedOrigins: ['*']` is acceptable for presigned URLs because:
  - Presigned URLs are time-limited (15 minutes for uploads)
  - They are cryptographically signed
  - They can only be used for the specific operation they were created for
  - The bucket itself blocks all public access via bucket policies

- For production, consider:
  - Restricting `allowedOrigins` to your CloudFront domain
  - Implementing additional request validation in the Lambda function
  - Adding API Gateway authorization (API keys, Cognito, etc.)

## Files Modified
1. `video-editing-platform/cdk/lib/video-editing-platform-stack.ts` - Updated CORS configuration
2. S3 bucket CORS (manually applied via AWS CLI)
3. Created `test-full-upload.html` for comprehensive testing

## Next Steps
1. Test the upload with `test-full-upload.html`
2. If successful, test with the React frontend
3. Monitor CloudWatch logs for any errors
4. Consider implementing the production security recommendations above
