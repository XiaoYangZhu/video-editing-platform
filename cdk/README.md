# Video Intelligent Editing Platform - CDK Infrastructure

This directory contains the AWS CDK infrastructure code for the Video Intelligent Editing Platform. The infrastructure is defined using TypeScript and deploys all necessary AWS resources.

## Architecture Overview

The CDK stack provisions:
- **S3 Buckets**: Video storage and frontend hosting
- **DynamoDB Table**: Job status tracking
- **Lambda Functions**: Upload, Analysis, Extract, Synthesize, Status handlers
- **API Gateway**: REST API endpoints
- **CloudFront Distribution**: Frontend content delivery
- **IAM Roles & Policies**: Least-privilege access control

## Prerequisites

- Node.js 18.x or later
- AWS CLI configured with credentials
- AWS CDK CLI: `npm install -g aws-cdk`
- Python 3.12 (for Lambda functions)

## Quick Start

### First-Time Setup

```bash
# Install dependencies
npm install

# Bootstrap CDK (first time only)
./scripts/bootstrap.sh

# Deploy to development
./scripts/deploy.sh dev
```

### Regular Deployment

```bash
# Build TypeScript
npm run build

# Deploy to development
npm run deploy:dev

# Deploy to production
npm run deploy:prod
```

## Project Structure

```
cdk/
├── bin/
│   └── cdk.ts              # CDK app entry point
├── lib/
│   └── video-editing-platform-stack.ts  # Main stack definition
├── scripts/
│   ├── bootstrap.sh        # Bootstrap helper script
│   └── deploy.sh          # Deployment helper script
├── test/                   # Unit tests
├── cdk.json               # CDK configuration
├── cdk.context.json       # Environment-specific settings
├── package.json           # Dependencies and scripts
└── tsconfig.json          # TypeScript configuration
```

## Configuration

### Environment Variables

Configuration is managed through `cdk.json` context:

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

### Environment-Specific Configuration

The `cdk.context.json` file contains environment-specific settings:

- **dev**: Development environment with minimal costs
- **staging**: Pre-production testing environment
- **prod**: Production environment with full features

Override context values at deployment:

```bash
npm run deploy -- --context environment=staging --context videoRetentionDays=14
```

## Available Commands

### Build & Compile

```bash
npm run build          # Compile TypeScript to JavaScript
npm run watch          # Watch for changes and compile
```

### Deployment

```bash
npm run deploy         # Deploy all stacks (default environment)
npm run deploy:dev     # Deploy to development environment
npm run deploy:prod    # Deploy to production environment
```

### Stack Management

```bash
npm run synth          # Synthesize CloudFormation template
npm run synth:dev      # Synthesize for development
npm run synth:prod     # Synthesize for production

npm run diff           # Compare deployed stack with current state
npm run diff:dev       # Diff for development
npm run diff:prod      # Diff for production

npm run list           # List all stacks
```

### Cleanup

```bash
npm run destroy        # Destroy all stacks (default environment)
npm run destroy:dev    # Destroy development environment
npm run destroy:prod   # Destroy production environment
```

### Bootstrap

```bash
npm run bootstrap      # Bootstrap CDK in current account/region
./scripts/bootstrap.sh # Interactive bootstrap script
```

### Testing

```bash
npm test               # Run unit tests
npm run test -- --watch  # Run tests in watch mode
```

## Stack Outputs

After deployment, the stack outputs important values:

| Output | Description | Usage |
|--------|-------------|-------|
| `ApiEndpoint` | API Gateway URL | Configure in frontend `.env` |
| `CloudFrontDistributionUrl` | Frontend URL | Access the web application |
| `VideoBucketName` | S3 bucket for videos | Reference in Lambda functions |
| `VideoJobsTableName` | DynamoDB table | Reference in Lambda functions |
| `CloudFrontDistributionId` | CloudFront ID | Cache invalidation |

View outputs:

```bash
aws cloudformation describe-stacks \
  --stack-name video-editing-platform-dev \
  --query 'Stacks[0].Outputs'
```

## Resource Naming Convention

Resources follow this naming pattern:
```
{projectName}-{resourceType}-{accountId}-{environment}
```

Examples:
- `video-editing-platform-videos-123456789012-dev`
- `video-editing-platform-video-jobs-dev`
- `video-editing-platform-upload-dev`

## IAM Roles

The stack creates separate IAM roles for each Lambda function following the principle of least privilege:

- **UploadLambdaRole**: S3 write, DynamoDB write
- **AnalysisLambdaRole**: S3 read, Bedrock invoke, DynamoDB read/write, Lambda invoke
- **ExtractLambdaRole**: S3 read/write, MediaConvert, DynamoDB read/write, Lambda invoke
- **SynthesizeLambdaRole**: S3 read/write, MediaConvert, DynamoDB read/write
- **StatusLambdaRole**: DynamoDB read, S3 read (for signed URLs)

## Lambda Functions

| Function | Runtime | Timeout | Memory | Purpose |
|----------|---------|---------|--------|---------|
| Upload | Python 3.12 | 30s | 256MB | Generate presigned URLs |
| Analysis | Python 3.12 | 300s | 512MB | Bedrock video analysis |
| Extract | Python 3.12 | 900s | 512MB | MediaConvert segment extraction |
| Synthesize | Python 3.12 | 900s | 512MB | MediaConvert video synthesis |
| Status | Python 3.12 | 30s | 256MB | Query job status |

## API Gateway Endpoints

| Method | Path | Lambda | Purpose |
|--------|------|--------|---------|
| POST | `/upload/initiate` | Upload | Initiate video upload |
| POST | `/analyze` | Analysis | Start video analysis |
| GET | `/status/{videoId}` | Status | Get job status |

## S3 Bucket Structure

### Video Bucket
```
video-editing-platform-videos-{account}-{env}/
├── {video-id-1}/
│   ├── original.mp4
│   ├── segments/
│   │   ├── segment-001.mp4
│   │   ├── segment-002.mp4
│   │   └── segment-003.mp4
│   └── synthesized.mp4
└── {video-id-2}/
    └── ...
```

### Frontend Bucket
```
video-editing-platform-frontend-{account}-{env}/
├── index.html
├── static/
│   ├── css/
│   ├── js/
│   └── media/
└── ...
```

## DynamoDB Schema

**Table**: `video-editing-platform-video-jobs-{env}`

**Primary Key**: `videoId` (String)

**Attributes**:
- `videoId`: Unique identifier
- `fileName`: Original file name
- `uploadStatus`: Upload status (completed|processing|failed)
- `analysisStatus`: Analysis status
- `extractionStatus`: Extraction status
- `synthesisStatus`: Synthesis status
- `analysisResult`: Array of segment timestamps
- `error`: Error message if any
- `createdAt`: Creation timestamp
- `updatedAt`: Last update timestamp
- `ttl`: Time-to-live for automatic cleanup

**GSI**: `uploadTimestamp-index` for querying recent uploads

## CloudFront Configuration

- **Origin**: S3 frontend bucket with OAI
- **Caching**: Separate policies for HTML (no cache) and static assets (7 days)
- **Compression**: Gzip and Brotli enabled
- **HTTPS**: Redirect HTTP to HTTPS
- **Error Pages**: 404/403 redirect to index.html (SPA routing)
- **Price Class**: PRICE_CLASS_100 (dev), PRICE_CLASS_ALL (prod)

## Cost Optimization

### Development Environment
- S3 lifecycle: Delete after 7 days
- DynamoDB: On-demand billing
- CloudFront: Price Class 100 (North America, Europe)
- No CloudFront logging
- No DynamoDB point-in-time recovery

### Production Environment
- S3 lifecycle: Delete after 30 days, transition to IA after 7 days
- DynamoDB: On-demand billing with PITR enabled
- CloudFront: Price Class All (global)
- CloudFront logging enabled
- DynamoDB point-in-time recovery enabled

## Security Features

- **Encryption at Rest**: All S3 buckets and DynamoDB tables
- **Encryption in Transit**: HTTPS/TLS for all communications
- **IAM Least Privilege**: Separate roles with minimal permissions
- **S3 Block Public Access**: Enabled on all buckets
- **Presigned URL Expiration**: 15 minutes for uploads, 1 hour for playback
- **CORS**: Configured for frontend origin only
- **CloudFront OAI**: Secure S3 access without public bucket policy

## Monitoring & Logging

### CloudWatch Logs
- API Gateway access logs
- Lambda function logs
- CloudFront access logs (prod only)

### CloudWatch Metrics
- Lambda invocations, errors, duration
- API Gateway requests, latency, errors
- DynamoDB read/write capacity
- S3 bucket size, requests

### Alarms (Production)
Consider adding CloudWatch alarms for:
- Lambda error rate > 5%
- API Gateway 5xx errors > 10
- DynamoDB throttling events
- S3 bucket size > threshold

## Troubleshooting

### Build Errors

```bash
# Clean and rebuild
rm -rf node_modules cdk.out
npm install
npm run build
```

### Deployment Errors

```bash
# Check CloudFormation events
aws cloudformation describe-stack-events \
  --stack-name video-editing-platform-dev \
  --max-items 20

# View detailed error
npm run synth:dev
```

### Lambda Deployment Issues

```bash
# Verify Lambda code exists
ls -la ../lambda/upload/
ls -la ../lambda/analyze/

# Check Lambda function
aws lambda get-function \
  --function-name video-editing-platform-upload-dev
```

## Development Workflow

1. **Make Changes**: Edit TypeScript files in `lib/`
2. **Build**: `npm run build`
3. **Test**: `npm test`
4. **Diff**: `npm run diff:dev` to preview changes
5. **Deploy**: `npm run deploy:dev`
6. **Verify**: Check CloudFormation console and test endpoints

## Testing

```bash
# Run all tests
npm test

# Run specific test file
npm test -- video-editing-platform-stack.test.ts

# Run with coverage
npm test -- --coverage

# Watch mode
npm test -- --watch
```

## Useful CDK Commands

```bash
# List all stacks
cdk list

# Synthesize specific stack
cdk synth video-editing-platform-dev

# Deploy specific stack
cdk deploy video-editing-platform-dev

# Destroy specific stack
cdk destroy video-editing-platform-dev

# View stack template
cdk synth video-editing-platform-dev --json

# View stack metadata
cdk metadata video-editing-platform-dev
```

## Best Practices

1. **Always run `npm run diff` before deploying to production**
2. **Test in development environment first**
3. **Review CloudFormation changeset before confirming**
4. **Tag all resources appropriately**
5. **Use environment-specific configurations**
6. **Enable CloudTrail for audit logging**
7. **Implement proper backup strategies**
8. **Monitor costs regularly**
9. **Keep CDK and dependencies updated**
10. **Document any manual configuration changes**

## Support

For issues or questions:
1. Check CloudWatch Logs for errors
2. Review CloudFormation stack events
3. Consult AWS CDK documentation
4. Check project documentation in parent README.md
