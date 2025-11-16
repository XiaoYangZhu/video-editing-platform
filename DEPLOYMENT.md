# Deployment Guide

This guide provides step-by-step instructions for deploying the Video Intelligent Editing Platform.

## Prerequisites

### Required Software
- **Node.js**: Version 18.x or later
- **Python**: Version 3.12 or later
- **AWS CLI**: Version 2.x configured with credentials
- **AWS CDK CLI**: Install globally with `npm install -g aws-cdk`

### AWS Account Requirements
- Active AWS account with appropriate permissions
- Access to the following services:
  - Amazon Bedrock (with Nova Pro model access)
  - AWS Lambda
  - Amazon S3
  - Amazon DynamoDB
  - AWS MediaConvert
  - Amazon API Gateway
  - Amazon CloudFront
  - AWS IAM

### Enable Amazon Bedrock Nova Pro
1. Navigate to the Amazon Bedrock console
2. Go to "Model access" in the left navigation
3. Click "Manage model access"
4. Enable "Amazon Nova Pro"
5. Wait for access to be granted (usually instant)

## Initial Setup

### 1. Configure AWS Credentials

Ensure your AWS CLI is configured with credentials:

```bash
aws configure
```

Verify your configuration:

```bash
aws sts get-caller-identity
```

### 2. Bootstrap CDK (First Time Only)

Bootstrap your AWS account for CDK deployments:

```bash
cd cdk
cdk bootstrap aws://ACCOUNT-ID/REGION
```

Replace `ACCOUNT-ID` with your AWS account ID and `REGION` with your target region (e.g., us-east-1).

## Deployment Steps

### Quick Start (Automated Deployment)

For a complete automated deployment, use the deployment script:

```bash
# Deploy to development environment
./scripts/deploy-frontend.sh dev

# Deploy to production environment
./scripts/deploy-frontend.sh prod
```

This script will:
1. Export CDK outputs (if stack exists)
2. Build the frontend with proper configuration
3. Deploy the CDK stack (including frontend to S3)
4. Invalidate CloudFront cache
5. Display deployment information

**Note**: The first deployment may take 15-20 minutes due to CloudFront distribution creation.

### Manual Deployment (Step-by-Step)

If you prefer manual control over each step:

#### Step 1: Install Dependencies

Install CDK dependencies:
```bash
cd cdk
npm install
```

Install frontend dependencies:
```bash
cd ../frontend
npm install
```

#### Step 2: Build CDK Project

```bash
cd cdk
npm run build
```

#### Step 3: Review Infrastructure Changes

Preview the CloudFormation template that will be generated:

```bash
npm run synth
```

Compare with deployed stack (if updating):

```bash
npm run diff
```

#### Step 4: Deploy Infrastructure (First Time)

For the first deployment, deploy without frontend:

```bash
npm run deploy
```

This command will:
- Create S3 buckets for video storage and frontend hosting
- Create DynamoDB table for job tracking
- Deploy Lambda functions
- Create API Gateway endpoints
- Set up CloudFront distribution
- Configure IAM roles and policies

**Important**: Review the changes and type 'y' to confirm deployment.

#### Step 5: Note Output Values

After deployment completes, CDK will output important values:

```
Outputs:
video-editing-platform-dev.ApiEndpoint = https://xxxxx.execute-api.us-east-1.amazonaws.com/prod
video-editing-platform-dev.CloudFrontUrl = https://xxxxx.cloudfront.net
video-editing-platform-dev.VideoBucketName = video-editing-platform-dev-xxxxx
video-editing-platform-dev.DynamoDBTableName = video-editing-platform-dev-VideoJobs
```

Export these outputs to a JSON file:
```bash
npm run export-outputs
```

This creates `cdk-outputs.json` which will be used by the frontend build.

#### Step 6: Build Frontend with Configuration

The frontend build script automatically reads CDK outputs:

```bash
cd ../frontend
npm run build:deploy
```

This will:
- Read API endpoint from CDK outputs
- Configure environment variables
- Build optimized production bundle
- Disable source maps for smaller size

#### Step 7: Deploy Frontend to S3

Deploy the built frontend and invalidate CloudFront cache:

```bash
cd ../cdk
npm run deploy
```

The CDK BucketDeployment construct will:
- Upload all files from `frontend/build` to S3
- Set appropriate cache headers
- Invalidate CloudFront distribution
- Prune old files

## Verification

### 1. Test API Endpoints

Test the upload initiation endpoint:

```bash
curl -X POST https://YOUR-API-ENDPOINT/api/upload/initiate \
  -H "Content-Type: application/json" \
  -d '{"fileName":"test.mp4","fileSize":1000000,"contentType":"video/mp4"}'
```

### 2. Access Frontend

Open the CloudFront URL in your browser:

```
https://xxxxx.cloudfront.net
```

### 3. Test Complete Workflow

1. Upload a test video file
2. Enter an analysis dimension
3. Monitor progress
4. View synthesized video

## Configuration Options

### Modify Context Variables

Edit `cdk/cdk.json` to change configuration:

```json
{
  "context": {
    "projectName": "video-editing-platform",
    "environment": "dev",
    "videoRetentionDays": 30,
    "maxVideoSizeGB": 5,
    "statusPollingIntervalSeconds": 2
  }
}
```

After changes, redeploy:

```bash
cd cdk
npm run deploy
```

## Updating the Deployment

### Update Everything (Recommended)

Use the automated deployment script:

```bash
./scripts/deploy-frontend.sh dev
```

This will rebuild and redeploy all components.

### Update Lambda Functions Only

1. Modify Lambda code in `lambda/` directories
2. Redeploy:
   ```bash
   cd cdk
   npm run build
   npm run deploy
   ```

### Update Frontend Only

1. Modify frontend code in `frontend/src/`
2. Rebuild and redeploy:
   ```bash
   cd frontend
   npm run build:deploy
   cd ../cdk
   npm run deploy
   ```

The BucketDeployment will automatically:
- Upload new files
- Invalidate CloudFront cache
- Remove old files

### Update Infrastructure Only

1. Modify CDK code in `cdk/lib/`
2. Build and deploy:
   ```bash
   cd cdk
   npm run build
   npm run deploy
   ```

## Cleanup

To remove all deployed resources:

```bash
cd cdk
cdk destroy
```

**Warning**: This will delete all resources including S3 buckets and DynamoDB tables. Ensure you have backups of any important data.

## Troubleshooting

### CDK Bootstrap Errors

**Error**: "This stack uses assets, so the toolkit stack must be deployed"

**Solution**:
```bash
cd cdk
npm run bootstrap
```

Or specify account and region explicitly:
```bash
cdk bootstrap aws://ACCOUNT-ID/REGION
```

**Error**: "Unable to resolve AWS account to use"

**Solution**: Ensure AWS credentials are configured:
```bash
aws configure
aws sts get-caller-identity
```

### Bedrock Access Denied

**Error**: Lambda functions fail with "AccessDeniedException" when calling Bedrock

**Solutions**:
1. **Enable Model Access**:
   - Go to Amazon Bedrock console
   - Navigate to "Model access"
   - Enable "Amazon Nova Pro" model
   - Wait for approval (usually instant)

2. **Check Region Availability**:
   - Bedrock is not available in all regions
   - Supported regions: us-east-1, us-west-2, eu-west-1, ap-southeast-1
   - Verify your deployment region supports Bedrock

3. **Verify IAM Permissions**:
   ```bash
   aws bedrock list-foundation-models --region us-east-1
   ```

### MediaConvert Endpoint Not Found

**Error**: "Unable to describe MediaConvert endpoints"

**Solution**: MediaConvert endpoints are region-specific. Verify endpoint:

```bash
aws mediaconvert describe-endpoints --region us-east-1
```

The CDK stack automatically discovers and configures the endpoint. If issues persist:
1. Ensure MediaConvert is available in your region
2. Check IAM permissions for `mediaconvert:DescribeEndpoints`
3. Verify Lambda execution role has MediaConvert permissions

### Frontend Not Loading

**Issue**: CloudFront URL returns 404 or blank page

**Solutions**:
1. **Check CloudFront Status**:
   ```bash
   aws cloudfront get-distribution --id DISTRIBUTION-ID
   ```
   Status must be "Deployed" (can take 10-15 minutes)

2. **Verify S3 Bucket Contents**:
   ```bash
   aws s3 ls s3://FRONTEND-BUCKET-NAME/
   ```
   Should contain index.html and static/ directory

3. **Check Browser Console**:
   - Open browser developer tools (F12)
   - Look for CORS errors
   - Verify API endpoint is correct

4. **Verify Environment Variables**:
   - Check `.env.local` has correct API endpoint
   - Rebuild frontend: `npm run build`

5. **Clear CloudFront Cache**:
   ```bash
   aws cloudfront create-invalidation --distribution-id DISTRIBUTION-ID --paths "/*"
   ```

### Lambda Timeout Errors

**Error**: Lambda function times out during video processing

**Solutions**:
1. **For Analysis Lambda**:
   - Default timeout: 300 seconds (5 minutes)
   - Increase in CDK stack if needed
   - Check video file size (max 5GB recommended)
   - Verify Bedrock model is responding

2. **For Extract/Synthesize Lambda**:
   - Default timeout: 900 seconds (15 minutes)
   - MediaConvert jobs run asynchronously
   - Check MediaConvert job status in console
   - Verify S3 bucket permissions

3. **Check CloudWatch Logs**:
   ```bash
   aws logs tail /aws/lambda/video-editing-platform-dev-AnalysisLambda --follow
   ```

### DynamoDB Throttling

**Error**: "ProvisionedThroughputExceededException"

**Solution**: The table uses on-demand billing mode, so this should be rare. If it occurs:
1. Check for excessive polling from frontend
2. Increase polling interval in frontend configuration
3. Review DynamoDB metrics in CloudWatch

### S3 Upload Failures

**Error**: Presigned URL upload fails

**Solutions**:
1. **Check URL Expiration**:
   - Presigned URLs expire after 15 minutes
   - Request a new upload URL

2. **Verify CORS Configuration**:
   - CORS is configured in CDK stack
   - Check browser console for CORS errors

3. **Check File Size**:
   - Maximum file size: 5GB (configurable)
   - Verify file meets size requirements

4. **Network Issues**:
   - Large files may timeout on slow connections
   - Consider using S3 Transfer Acceleration (requires CDK modification)

### API Gateway Errors

**Error**: 403 Forbidden or 502 Bad Gateway

**Solutions**:
1. **Check Lambda Function Status**:
   ```bash
   aws lambda get-function --function-name video-editing-platform-dev-UploadLambda
   ```

2. **Verify API Gateway Integration**:
   - Check API Gateway console
   - Test Lambda integration directly

3. **Review CloudWatch Logs**:
   ```bash
   aws logs tail /aws/apigateway/video-editing-platform-dev --follow
   ```

### Deployment Failures

**Error**: CDK deployment fails with resource conflicts

**Solutions**:
1. **Check Existing Resources**:
   ```bash
   npm run list
   ```

2. **Clean Up Failed Stack**:
   ```bash
   npm run destroy:dev
   npm run deploy:dev
   ```

3. **Check CloudFormation Events**:
   - Go to CloudFormation console
   - Review stack events for error details

### Cost Optimization Issues

**Issue**: Unexpected AWS costs

**Solutions**:
1. **Enable Cost Allocation Tags**:
   - All resources tagged with `Project=video-editing-platform`
   - Filter Cost Explorer by tag

2. **Review S3 Lifecycle Policies**:
   - Videos deleted after retention period (default: 30 days)
   - Adjust in `cdk.json` if needed

3. **Monitor Bedrock Usage**:
   - Check Bedrock console for token usage
   - Implement request throttling if needed

4. **Clean Up Test Resources**:
   ```bash
   npm run destroy:dev
   ```

### Common Error Messages

| Error | Cause | Solution |
|-------|-------|----------|
| `ResourceNotFoundException` | Resource doesn't exist | Verify deployment completed successfully |
| `AccessDeniedException` | IAM permissions issue | Check Lambda execution role permissions |
| `ThrottlingException` | Rate limit exceeded | Implement exponential backoff |
| `ValidationException` | Invalid input parameters | Check request payload format |
| `ServiceUnavailableException` | AWS service issue | Retry after a few minutes |

### Getting Help

If you continue to experience issues:

1. **Check CloudWatch Logs**:
   ```bash
   # List log groups
   aws logs describe-log-groups --log-group-name-prefix /aws/lambda/video-editing-platform
   
   # Tail specific log
   aws logs tail /aws/lambda/FUNCTION-NAME --follow
   ```

2. **Review CloudFormation Stack**:
   - Go to CloudFormation console
   - Check stack events and outputs
   - Review resource status

3. **Verify Service Quotas**:
   ```bash
   aws service-quotas list-service-quotas --service-code lambda
   ```

4. **Check AWS Service Health**:
   - Visit [AWS Service Health Dashboard](https://status.aws.amazon.com/)
   - Check for regional service issues

## Monitoring

### CloudWatch Logs

View Lambda function logs:

```bash
aws logs tail /aws/lambda/video-editing-platform-dev-UploadFunction --follow
aws logs tail /aws/lambda/video-editing-platform-dev-AnalyzeFunction --follow
```

### CloudWatch Metrics

Monitor in AWS Console:
- Lambda invocations and errors
- API Gateway requests and latency
- S3 bucket size and requests
- DynamoDB read/write capacity

### Cost Monitoring

Track costs in AWS Cost Explorer:
- Filter by tag: `Project=video-editing-platform`
- Monitor Bedrock token usage
- Track MediaConvert processing minutes

## Security Best Practices

1. **Enable MFA** on AWS account
2. **Use IAM roles** instead of access keys where possible
3. **Enable CloudTrail** for audit logging
4. **Review IAM policies** regularly
5. **Enable S3 bucket versioning** for important data
6. **Use AWS Secrets Manager** for sensitive configuration
7. **Enable AWS WAF** on CloudFront for production

## Production Considerations

Before deploying to production:

1. **Change environment** in `cdk.json` to `prod`
2. **Enable CloudFront custom domain** with SSL certificate
3. **Configure CloudWatch alarms** for critical metrics
4. **Set up backup strategy** for DynamoDB
5. **Implement API throttling** and rate limiting
6. **Enable AWS X-Ray** for distributed tracing
7. **Configure S3 lifecycle policies** appropriately
8. **Review and optimize Lambda memory/timeout** settings
9. **Enable CloudFront access logs**
10. **Implement proper error handling** and user notifications

## Support

For issues or questions:
1. Check CloudWatch Logs for error details
2. Review AWS service health dashboard
3. Consult AWS documentation for specific services
4. Create an issue in the project repository
