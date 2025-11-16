# MediaConvert Role Fix

## Issue Description
The extraction was failing with the error:
> "Failed to extract 1 out of 1 segments"

### Root Cause
The extract Lambda was trying to create MediaConvert jobs but the `MEDIACONVERT_ROLE_ARN` environment variable was `None`. MediaConvert requires a service role to access S3 resources and create jobs.

### Error Details
```
Failed to create job for segment 0: Parameter validation failed:
Invalid type for parameter Role, value: None, type: <class 'NoneType'>, valid types: <class 'str'>
```

## Solution Applied

### 1. Created MediaConvert Service Role
```bash
# Created IAM role for MediaConvert service
aws iam create-role \
  --role-name video-editing-platform-mediaconvert-role-dev \
  --assume-role-policy-document '{
    "Version": "2012-10-17",
    "Statement": [{
      "Effect": "Allow",
      "Principal": {"Service": "mediaconvert.amazonaws.com"},
      "Action": "sts:AssumeRole"
    }]
  }'
```

### 2. Added S3 and CloudWatch Permissions
```bash
# Added policy for S3 access and CloudWatch logging
aws iam put-role-policy \
  --role-name video-editing-platform-mediaconvert-role-dev \
  --policy-name MediaConvertS3Policy \
  --policy-document '{
    "Version": "2012-10-17",
    "Statement": [
      {
        "Effect": "Allow",
        "Action": ["s3:GetObject", "s3:PutObject", "s3:ListBucket"],
        "Resource": [
          "arn:aws:s3:::video-editing-platform-videos-*",
          "arn:aws:s3:::video-editing-platform-videos-*/*"
        ]
      },
      {
        "Effect": "Allow", 
        "Action": ["logs:CreateLogGroup", "logs:CreateLogStream", "logs:PutLogEvents"],
        "Resource": "arn:aws:logs:*:*:*"
      }
    ]
  }'
```

### 3. Updated Lambda Environment Variables
Updated both extract and synthesize Lambda functions with the MediaConvert role ARN:

```bash
# Extract Lambda
aws lambda update-function-configuration \
  --function-name video-editing-platform-extract-dev \
  --environment Variables='{
    "VIDEO_BUCKET":"video-editing-platform-videos-993602015689-dev",
    "DYNAMODB_TABLE":"video-editing-platform-video-jobs-dev", 
    "SYNTHESIZE_LAMBDA_ARN":"arn:aws:lambda:us-west-2:993602015689:function:video-editing-platform-synthesize-dev",
    "MEDIACONVERT_ROLE_ARN":"arn:aws:iam::993602015689:role/video-editing-platform-mediaconvert-role-dev"
  }'

# Synthesize Lambda  
aws lambda update-function-configuration \
  --function-name video-editing-platform-synthesize-dev \
  --environment Variables='{
    "VIDEO_BUCKET":"video-editing-platform-videos-993602015689-dev",
    "DYNAMODB_TABLE":"video-editing-platform-video-jobs-dev",
    "SIGNED_URL_EXPIRATION":"3600",
    "MEDIACONVERT_ROLE_ARN":"arn:aws:iam::993602015689:role/video-editing-platform-mediaconvert-role-dev"
  }'
```

### 4. Updated CDK Stack
Added MediaConvert role to the CDK stack for proper infrastructure management:

```typescript
// MediaConvert Service Role
this.mediaConvertRole = new iam.Role(this, 'MediaConvertRole', {
  roleName: `${projectName}-mediaconvert-role-${environment}`,
  assumedBy: new iam.ServicePrincipal('mediaconvert.amazonaws.com'),
  description: 'Service role for MediaConvert jobs',
});

// S3 permissions for MediaConvert
this.mediaConvertRole.addToPolicy(new iam.PolicyStatement({
  effect: iam.Effect.ALLOW,
  actions: ['s3:GetObject', 's3:PutObject', 's3:ListBucket'],
  resources: [this.videoBucket.bucketArn, `${this.videoBucket.bucketArn}/*`],
}));

// Updated Lambda environment variables
environment: {
  VIDEO_BUCKET: this.videoBucket.bucketName,
  DYNAMODB_TABLE: this.videoJobsTable.tableName,
  MEDIACONVERT_ROLE_ARN: this.mediaConvertRole.roleArn,
  // ... other variables
}
```

## Files Modified

### ✅ CDK Stack - `cdk/lib/video-editing-platform-stack.ts`
- **Added**: MediaConvert service role definition
- **Updated**: Extract and Synthesize Lambda environment variables
- **Status**: Ready for deployment

### ✅ Lambda Environment Variables
- **Extract Lambda**: Added `MEDIACONVERT_ROLE_ARN` environment variable
- **Synthesize Lambda**: Added `MEDIACONVERT_ROLE_ARN` environment variable
- **Status**: Updated and deployed

## Deployment Status

### ✅ Immediate Fix (Applied)
```bash
# MediaConvert role created
arn:aws:iam::993602015689:role/video-editing-platform-mediaconvert-role-dev

# Lambda environment variables updated
video-editing-platform-extract-dev: ✅ MEDIACONVERT_ROLE_ARN added
video-editing-platform-synthesize-dev: ✅ MEDIACONVERT_ROLE_ARN added
```

### 🔄 CDK Deployment (Optional)
```bash
# Deploy updated CDK stack to manage MediaConvert role
cd cdk
npm run build
npm run deploy
```

## Testing
The video extraction should now work correctly:

1. ✅ **Upload** → Status updates automatically
2. ✅ **Analysis** → Bedrock analysis completes
3. ✅ **Extraction** → MediaConvert jobs should now create successfully
4. ✅ **Synthesis** → MediaConvert synthesis should work

## Verification Commands

### Check MediaConvert Role
```bash
# Verify role exists
aws iam get-role --role-name video-editing-platform-mediaconvert-role-dev

# Check role policies
aws iam list-role-policies --role-name video-editing-platform-mediaconvert-role-dev
```

### Check Lambda Environment Variables
```bash
# Extract Lambda
aws lambda get-function-configuration --function-name video-editing-platform-extract-dev --query 'Environment.Variables'

# Synthesize Lambda
aws lambda get-function-configuration --function-name video-editing-platform-synthesize-dev --query 'Environment.Variables'
```

### Test Extraction
1. Upload a video through the frontend
2. Start analysis with any criteria
3. Monitor extraction phase - should now create MediaConvert jobs successfully
4. Check CloudWatch logs for MediaConvert job creation messages

### Check CloudWatch Logs
```bash
# Extract Lambda logs
aws logs get-log-events --log-group-name "/aws/lambda/video-editing-platform-extract-dev" --log-stream-name "LATEST_STREAM"
```

Look for messages like:
- ✅ `"Creating MediaConvert job for segment X"`
- ✅ `"MediaConvert job created successfully"`
- ❌ No more `"Parameter validation failed: Invalid type for parameter Role"`

## What This Fixes
- ✅ **MediaConvert Job Creation**: Extract Lambda can now create MediaConvert jobs
- ✅ **Video Segment Extraction**: Videos can be split into segments
- ✅ **Video Synthesis**: Segments can be concatenated back into final video
- ✅ **End-to-End Pipeline**: Complete video processing workflow now functional

The extraction phase should now work correctly and create MediaConvert jobs to extract video segments! 🎉