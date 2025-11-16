# Quick Start Guide

Get the Video Intelligent Editing Platform up and running in minutes!

## Prerequisites

- Node.js 18+ installed
- AWS CLI configured with credentials
- AWS CDK CLI installed: `npm install -g aws-cdk`
- Amazon Bedrock Nova Pro access enabled in your AWS account

## One-Command Deployment

```bash
# 1. Bootstrap CDK (first time only)
cd cdk && npm run bootstrap && cd ..

# 2. Install dependencies
cd cdk && npm install && cd ../frontend && npm install && cd ..

# 3. Deploy everything
./scripts/deploy-frontend.sh dev
```

That's it! The script will:
- ✅ Build the frontend with proper configuration
- ✅ Deploy all AWS infrastructure (Lambda, S3, DynamoDB, API Gateway, CloudFront)
- ✅ Upload frontend to S3
- ✅ Invalidate CloudFront cache
- ✅ Display your application URLs

## Access Your Application

After deployment completes (15-20 minutes for first deployment), you'll see:

```
🌐 Access your application:
   - Frontend URL: https://xxxxx.cloudfront.net
   - API Endpoint: https://xxxxx.execute-api.us-east-1.amazonaws.com/prod
```

Open the Frontend URL in your browser to start using the platform!

## What Gets Deployed

### AWS Resources Created

- **S3 Buckets**: 
  - Video storage bucket (with lifecycle policies)
  - Frontend hosting bucket
  
- **DynamoDB Table**: 
  - Job status tracking with TTL

- **Lambda Functions** (5 total):
  - Upload handler
  - Analysis handler (Bedrock Nova Pro)
  - Extract handler (MediaConvert)
  - Synthesize handler (MediaConvert)
  - Status handler

- **API Gateway**: 
  - REST API with 3 endpoints
  - CORS enabled

- **CloudFront Distribution**: 
  - Global CDN for frontend
  - HTTPS enabled
  - Caching optimized

- **IAM Roles & Policies**: 
  - Least-privilege access for each Lambda

### Estimated Costs

Development usage (testing):
- **~$5-10/month** for infrastructure
- **~$0.01-0.05 per video** processed (Bedrock + MediaConvert)

Production usage will vary based on:
- Number of videos processed
- Video length and size
- Storage duration
- API request volume

## Using the Platform

### 1. Upload a Video

- Click "Choose File" or drag-and-drop
- Supported formats: MP4, MOV, AVI
- Max size: 5GB
- Upload progress shown in real-time

### 2. Analyze Video

- Enter analysis dimension (e.g., "Extract all goal-scoring segments")
- Click "Analyze Video"
- AI analyzes video content using Bedrock Nova Pro
- Progress tracked in real-time

### 3. Extract Segments

- Automatically triggered after analysis
- MediaConvert extracts identified segments
- Progress shown with percentage

### 4. Synthesize Final Video

- Automatically triggered after extraction
- MediaConvert concatenates segments
- Creates final edited video

### 5. View Result

- Video player appears when synthesis completes
- Play, pause, seek controls available
- Download option available

## Updating the Application

### Update Frontend

```bash
# Make changes to frontend code
cd frontend/src
# ... edit files ...

# Rebuild and deploy
cd ../..
./scripts/deploy-frontend.sh dev
```

### Update Lambda Functions

```bash
# Make changes to Lambda code
cd lambda/analyze
# ... edit files ...

# Deploy
cd ../../cdk
npm run build
npm run deploy
```

## Cleanup

To remove all resources and stop incurring costs:

```bash
cd cdk
npm run destroy
```

**Warning**: This deletes all data including uploaded videos!

## Troubleshooting

### Bedrock Access Denied

Enable Amazon Bedrock Nova Pro:
1. Go to Amazon Bedrock console
2. Click "Model access" → "Manage model access"
3. Enable "Amazon Nova Pro"
4. Wait for approval (usually instant)

### Frontend Not Loading

CloudFront distribution takes 10-15 minutes to deploy. Check status:

```bash
aws cloudfront list-distributions --query "DistributionList.Items[?Comment=='CloudFront distribution for video-editing-platform frontend'].Status"
```

Wait until status is "Deployed".

### API Errors

Check Lambda logs:

```bash
aws logs tail /aws/lambda/video-editing-platform-dev-AnalysisLambda --follow
```

### Need Help?

See detailed troubleshooting in [DEPLOYMENT.md](./DEPLOYMENT.md)

## Next Steps

- Read [DEPLOYMENT.md](./DEPLOYMENT.md) for detailed deployment options
- Review [README.md](./README.md) for architecture details
- Check [scripts/README.md](./scripts/README.md) for automation scripts
- Explore Lambda code in `lambda/` directories
- Customize CDK stack in `cdk/lib/`

## Architecture Overview

```
User Browser
    ↓
CloudFront (CDN)
    ↓
React Frontend (S3)
    ↓
API Gateway
    ↓
Lambda Functions
    ↓
├─ Bedrock Nova Pro (AI Analysis)
├─ MediaConvert (Video Processing)
├─ S3 (Video Storage)
└─ DynamoDB (Job Tracking)
```

## Key Features

✨ **AI-Powered Analysis**: Uses Amazon Bedrock Nova Pro for intelligent video understanding

🎬 **Professional Video Processing**: AWS MediaConvert for high-quality segment extraction

⚡ **Serverless Architecture**: Auto-scaling, pay-per-use, no servers to manage

🌍 **Global CDN**: CloudFront delivers frontend with low latency worldwide

📊 **Real-Time Progress**: WebSocket-like polling for live status updates

🔒 **Secure**: IAM roles, presigned URLs, HTTPS everywhere

💰 **Cost-Effective**: Only pay for what you use, automatic cleanup

## Support

For issues or questions:
1. Check [DEPLOYMENT.md](./DEPLOYMENT.md) troubleshooting section
2. Review CloudWatch Logs for errors
3. Verify AWS service quotas and limits
4. Check AWS Service Health Dashboard

---

**Ready to get started?** Run the deployment command and you'll be editing videos with AI in minutes! 🚀
