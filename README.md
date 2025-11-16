# Video Intelligent Editing Platform

A serverless video editing platform that uses AI to analyze videos, extract specific segments, and synthesize edited videos.

## Architecture

- **Frontend**: React-based web application hosted on S3 + CloudFront
- **Backend**: AWS Lambda functions orchestrated via API Gateway
- **Storage**: Amazon S3 for video files
- **Database**: Amazon DynamoDB for job status tracking
- **AI Analysis**: Amazon Bedrock Nova Pro for video understanding
- **Video Processing**: AWS MediaConvert for segment extraction and synthesis
- **Infrastructure**: AWS CDK (TypeScript)

## Project Structure

```
video-editing-platform/
├── cdk/                    # AWS CDK infrastructure code
│   ├── bin/               # CDK app entry point
│   ├── lib/               # CDK stack definitions
│   └── package.json       # CDK dependencies
├── lambda/                # Lambda function code
│   ├── upload/           # Upload initiation handler
│   ├── analyze/          # Video analysis handler
│   ├── extract/          # Segment extraction handler
│   ├── synthesize/       # Video synthesis handler
│   └── status/           # Status query handler
├── frontend/             # React frontend application
└── README.md            # This file
```

## Prerequisites

### Required Software
- **Node.js**: Version 18.x or later ([Download](https://nodejs.org/))
- **Python**: Version 3.12 or later ([Download](https://www.python.org/downloads/))
- **AWS CLI**: Version 2.x ([Installation Guide](https://docs.aws.amazon.com/cli/latest/userguide/getting-started-install.html))
- **AWS CDK CLI**: Install globally with `npm install -g aws-cdk`

### AWS Account Requirements
- Active AWS account with appropriate IAM permissions
- Access to the following AWS services:
  - **Amazon Bedrock** (with Nova Pro model access enabled)
  - **AWS Lambda**
  - **Amazon S3**
  - **Amazon DynamoDB**
  - **AWS MediaConvert**
  - **Amazon API Gateway**
  - **Amazon CloudFront**
  - **AWS IAM**

### Enable Amazon Bedrock Nova Pro
Before deployment, you must enable access to the Nova Pro model:

1. Navigate to the [Amazon Bedrock console](https://console.aws.amazon.com/bedrock/)
2. Go to "Model access" in the left navigation
3. Click "Manage model access"
4. Enable "Amazon Nova Pro"
5. Wait for access to be granted (usually instant)

## Quick Start

### Option 1: Automated Deployment (Recommended)

```bash
# 1. Clone the repository
cd video-editing-platform/cdk

# 2. Bootstrap CDK (first time only)
./scripts/bootstrap.sh

# 3. Deploy to development environment
./scripts/deploy.sh dev

# 4. Note the output values (API endpoint, CloudFront URL)
```

### Option 2: Manual Deployment

```bash
# 1. Navigate to CDK directory
cd video-editing-platform/cdk

# 2. Install dependencies
npm install

# 3. Bootstrap CDK (first time only)
npm run bootstrap

# 4. Build TypeScript
npm run build

# 5. Deploy infrastructure
npm run deploy:dev

# 6. Note the output values
```

## Deployment

### Step-by-Step Deployment Guide

#### 1. Configure AWS Credentials

Ensure your AWS CLI is configured with valid credentials:

```bash
aws configure
```

Verify your configuration:

```bash
aws sts get-caller-identity
```

#### 2. Bootstrap CDK (First Time Only)

Bootstrap your AWS account for CDK deployments:

```bash
cd cdk
npm run bootstrap
```

Or use the automated script:

```bash
./scripts/bootstrap.sh
```

#### 3. Install Dependencies

```bash
npm install
```

#### 4. Build TypeScript

```bash
npm run build
```

#### 5. Deploy Infrastructure

For development environment:
```bash
npm run deploy:dev
```

For production environment:
```bash
npm run deploy:prod
```

For custom environment:
```bash
npm run deploy -- --context environment=staging
```

#### 6. Save Output Values

After deployment, CDK will output important values:

```
Outputs:
video-editing-platform-dev.ApiEndpoint = https://xxxxx.execute-api.us-east-1.amazonaws.com/dev
video-editing-platform-dev.CloudFrontDistributionUrl = https://xxxxx.cloudfront.net
video-editing-platform-dev.VideoBucketName = video-editing-platform-videos-xxxxx-dev
video-editing-platform-dev.VideoJobsTableName = video-editing-platform-video-jobs-dev
```

**Save these values** - you'll need them for frontend configuration and testing.

#### 7. Configure Frontend

1. Navigate to the frontend directory:
   ```bash
   cd ../frontend
   ```

2. Copy the environment template:
   ```bash
   cp .env.example .env.local
   ```

3. Edit `.env.local` with your API endpoint:
   ```
   REACT_APP_API_ENDPOINT=https://xxxxx.execute-api.us-east-1.amazonaws.com/dev
   REACT_APP_AWS_REGION=us-east-1
   ```

#### 8. Build and Deploy Frontend

```bash
npm install
npm run build
```

The frontend will be automatically deployed to S3 and served via CloudFront.

## Configuration

Configuration is managed through `cdk/cdk.json`:

- `projectName`: Project identifier (default: "video-editing-platform")
- `environment`: Deployment environment (default: "dev")
- `videoRetentionDays`: S3 lifecycle policy for video cleanup (default: 30)
- `maxVideoSizeGB`: Maximum allowed video file size (default: 5)
- `statusPollingIntervalSeconds`: Frontend polling interval (default: 2)

## Environment Variables

The CDK stack will automatically configure environment variables for Lambda functions:

- `VIDEO_BUCKET_NAME`: S3 bucket for video storage
- `DYNAMODB_TABLE_NAME`: DynamoDB table for job tracking
- `BEDROCK_MODEL_ID`: Bedrock model identifier (amazon.nova-pro-v1:0)
- `MEDIACONVERT_ROLE_ARN`: IAM role for MediaConvert jobs
- `MEDIACONVERT_ENDPOINT`: MediaConvert service endpoint

## Usage

1. Access the CloudFront URL provided after deployment
2. Upload a video file (MP4, MOV, or AVI, max 5GB)
3. Enter an analysis dimension (e.g., "Extract all goal-scoring segments")
4. Monitor progress through the UI
5. View the synthesized video when processing completes

## Development

### CDK Development

```bash
cd cdk
npm run watch    # Watch for changes and compile
npm run test     # Run unit tests
npm run synth    # Synthesize CloudFormation template
npm run diff     # Compare deployed stack with current state
```

### Lambda Development

Lambda functions are written in Python 3.12. Each function has its own directory with:
- `index.py`: Handler code
- `requirements.txt`: Python dependencies

### Frontend Development

```bash
cd frontend
npm start        # Start development server
npm run build    # Build for production
npm test         # Run tests
```

## Troubleshooting

### CDK Bootstrap Issues

If you encounter bootstrap errors, ensure your AWS account is bootstrapped for CDK:

```bash
cdk bootstrap aws://ACCOUNT-ID/REGION
```

### Bedrock Access

Ensure you have enabled Amazon Bedrock Nova Pro model access in your AWS account:
1. Navigate to Amazon Bedrock console
2. Go to Model access
3. Request access to Nova Pro model

### MediaConvert Endpoint

MediaConvert requires a regional endpoint. The CDK stack will automatically discover and configure this.

## Cost Considerations

- **S3**: Storage costs for videos (lifecycle policy deletes after 30 days)
- **Lambda**: Pay per invocation and execution time
- **API Gateway**: Pay per API call
- **DynamoDB**: On-demand pricing
- **Bedrock**: Pay per token for Nova Pro invocations
- **MediaConvert**: Pay per minute of video processed
- **CloudFront**: Data transfer and request costs

## Security

- All data encrypted at rest (S3, DynamoDB)
- All data encrypted in transit (HTTPS/TLS)
- IAM roles follow least privilege principle
- S3 presigned URLs expire after 15 minutes
- Video playback URLs expire after 1 hour
- CORS configured for frontend origin only

## License

See LICENSE file for details.

## Support

For issues and questions, please refer to the project documentation or create an issue in the repository.
