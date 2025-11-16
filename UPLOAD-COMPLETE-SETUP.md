# Upload Complete Lambda Setup Guide

## Overview
This guide ensures the upload-complete Lambda function is properly deployed to automatically update DynamoDB when S3 uploads finish.

## What This Fixes
- **Problem**: After S3 upload completes, DynamoDB still shows `uploadStatus: "processing"`
- **Solution**: S3 event triggers Lambda → Lambda updates DynamoDB to `uploadStatus: "completed"`

## Components

### 1. Upload Complete Lambda Function
- **File**: `lambda/upload-complete/index.py`
- **Purpose**: Updates DynamoDB when S3 upload completes
- **Trigger**: S3 ObjectCreated events for files ending with `/original.mp4`

### 2. IAM Role
- **Name**: `video-editing-platform-upload-complete-lambda-role-dev`
- **Permissions**: 
  - CloudWatch Logs (basic execution)
  - DynamoDB UpdateItem on video jobs table

### 3. S3 Event Notification
- **Trigger**: `s3:ObjectCreated:*` events
- **Filter**: Files ending with `/original.mp4`
- **Action**: Invoke upload-complete Lambda

## Deployment Options

### Option 1: Automated Script (Recommended)
```bash
# Run the deployment script
./scripts/deploy-upload-complete.sh
```

### Option 2: CDK Deployment
```bash
cd cdk
npm run build
npm run deploy
```

### Option 3: Manual AWS CLI (If CDK fails)
```bash
# 1. Create IAM Role
aws iam create-role \
  --role-name video-editing-platform-upload-complete-lambda-role-dev \
  --assume-role-policy-document '{
    "Version": "2012-10-17",
    "Statement": [{
      "Effect": "Allow",
      "Principal": {"Service": "lambda.amazonaws.com"},
      "Action": "sts:AssumeRole"
    }]
  }'

# 2. Attach basic execution policy
aws iam attach-role-policy \
  --role-name video-editing-platform-upload-complete-lambda-role-dev \
  --policy-arn arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole

# 3. Add DynamoDB permissions
aws iam put-role-policy \
  --role-name video-editing-platform-upload-complete-lambda-role-dev \
  --policy-name DynamoDBUpdatePolicy \
  --policy-document '{
    "Version": "2012-10-17",
    "Statement": [{
      "Effect": "Allow",
      "Action": ["dynamodb:UpdateItem"],
      "Resource": "arn:aws:dynamodb:us-west-2:ACCOUNT_ID:table/video-editing-platform-video-jobs-dev"
    }]
  }'

# 4. Create Lambda function
cd lambda/upload-complete
zip -r /tmp/upload-complete.zip .
aws lambda create-function \
  --function-name video-editing-platform-upload-complete-dev \
  --runtime python3.12 \
  --role arn:aws:iam::ACCOUNT_ID:role/video-editing-platform-upload-complete-lambda-role-dev \
  --handler index.handler \
  --zip-file fileb:///tmp/upload-complete.zip \
  --environment Variables='{DYNAMODB_TABLE=video-editing-platform-video-jobs-dev}'

# 5. Add S3 permission
aws lambda add-permission \
  --function-name video-editing-platform-upload-complete-dev \
  --principal s3.amazonaws.com \
  --action lambda:InvokeFunction \
  --source-arn arn:aws:s3:::BUCKET_NAME \
  --statement-id s3-upload-trigger

# 6. Configure S3 notification
aws s3api put-bucket-notification-configuration \
  --bucket BUCKET_NAME \
  --notification-configuration '{
    "LambdaFunctionConfigurations": [{
      "Id": "upload-complete-notification",
      "LambdaFunctionArn": "arn:aws:lambda:us-west-2:ACCOUNT_ID:function:video-editing-platform-upload-complete-dev",
      "Events": ["s3:ObjectCreated:*"],
      "Filter": {
        "Key": {
          "FilterRules": [{
            "Name": "suffix",
            "Value": "/original.mp4"
          }]
        }
      }
    }]
  }'
```

## Verification

### Check Lambda Function
```bash
aws lambda get-function --function-name video-editing-platform-upload-complete-dev
```

### Check S3 Notification
```bash
aws s3api get-bucket-notification-configuration --bucket BUCKET_NAME
```

### Test Upload Flow
1. Upload a video through the frontend
2. Check DynamoDB - status should automatically change from "processing" to "completed"
3. Analysis should work immediately after upload

## Troubleshooting

### Lambda Function Not Found
- Run CDK deployment: `cd cdk && npm run deploy`
- Or use manual AWS CLI commands above

### S3 Notification Not Working
- Check Lambda permissions: `aws lambda get-policy --function-name FUNCTION_NAME`
- Verify S3 notification config: `aws s3api get-bucket-notification-configuration --bucket BUCKET_NAME`

### DynamoDB Not Updating
- Check Lambda logs: `aws logs describe-log-groups --log-group-name-prefix "/aws/lambda/video-editing-platform-upload-complete"`
- Test Lambda manually with S3 event payload

### Permission Errors
- Ensure IAM role has DynamoDB UpdateItem permission
- Check role trust policy allows Lambda service

## Files Modified/Created

### New Files
- `lambda/upload-complete/index.py` - Lambda function code
- `lambda/upload-complete/shared/logger.py` - Shared logging utility
- `scripts/deploy-upload-complete.sh` - Deployment script

### Modified Files
- `cdk/lib/video-editing-platform-stack.ts` - Added upload-complete Lambda and S3 notification

## Flow Diagram
```
Frontend Upload → S3 Presigned POST → File Uploaded to S3
                                           ↓
                                    S3 Event: ObjectCreated
                                           ↓
                                  Upload Complete Lambda
                                           ↓
                              DynamoDB: uploadStatus = "completed"
                                           ↓
                                  Analysis Ready to Start
```

## Success Indicators
- ✅ Lambda function exists and is active
- ✅ S3 bucket has notification configuration
- ✅ New uploads automatically update DynamoDB status
- ✅ Analysis works immediately after upload completes