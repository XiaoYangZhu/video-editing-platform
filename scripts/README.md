# Deployment Scripts

This directory contains automation scripts for building and deploying the Video Intelligent Editing Platform.

## Scripts Overview

### `deploy-frontend.sh`

**Purpose**: Complete automated deployment of frontend and infrastructure

**Usage**:
```bash
./scripts/deploy-frontend.sh [environment]
```

**Arguments**:
- `environment` (optional): Deployment environment (`dev` or `prod`). Default: `dev`

**What it does**:
1. Exports CDK outputs from existing stack (if available)
2. Builds frontend with configuration from CDK outputs
3. Deploys CDK stack (including frontend to S3)
4. Invalidates CloudFront cache
5. Displays deployment information

**Example**:
```bash
# Deploy to development
./scripts/deploy-frontend.sh dev

# Deploy to production
./scripts/deploy-frontend.sh prod
```

**Output**:
- Frontend build in `frontend/build/`
- CDK outputs in `cdk/cdk-outputs.json`
- CloudFront URL and API endpoint displayed

**Time**: 15-20 minutes for first deployment, 5-10 minutes for updates

---

## Frontend Scripts

Located in `frontend/scripts/`:

### `build-with-config.sh`

**Purpose**: Build frontend with configuration from CDK outputs

**Usage**:
```bash
cd frontend
./scripts/build-with-config.sh
```

**What it does**:
1. Reads CDK outputs from `cdk/cdk-outputs.json`
2. Extracts API endpoint and CloudFront URL
3. Sets environment variables for React build
4. Runs optimized production build
5. Displays build size information

**Environment Variables Set**:
- `REACT_APP_API_ENDPOINT`: API Gateway endpoint URL
- `REACT_APP_AWS_REGION`: AWS region (default: us-east-1)
- `REACT_APP_MAX_VIDEO_SIZE_GB`: Maximum video size (default: 5)
- `REACT_APP_STATUS_POLLING_INTERVAL_MS`: Status polling interval (default: 2000)
- `REACT_APP_SUPPORTED_VIDEO_FORMATS`: Supported video formats
- `GENERATE_SOURCEMAP`: Disabled for production (false)
- `NODE_ENV`: Set to production

**Output**:
- Optimized build in `frontend/build/`
- Build size summary
- List of main JS and CSS files

**Time**: 1-2 minutes

---

## CDK Scripts

Located in `cdk/scripts/`:

### `export-outputs.sh`

**Purpose**: Export CDK stack outputs to JSON file

**Usage**:
```bash
cd cdk
./scripts/export-outputs.sh [environment]
```

**Arguments**:
- `environment` (optional): Stack environment (`dev` or `prod`). Default: `dev`

**What it does**:
1. Queries CloudFormation for stack outputs
2. Formats outputs as JSON
3. Saves to `cdk/cdk-outputs.json`

**Output File Format**:
```json
{
  "video-editing-platform-dev": {
    "ApiEndpoint": "https://xxxxx.execute-api.us-east-1.amazonaws.com/prod",
    "CloudFrontDistributionUrl": "https://xxxxx.cloudfront.net",
    "VideoBucketName": "video-editing-platform-videos-xxxxx-dev",
    "FrontendBucketName": "video-editing-platform-frontend-xxxxx-dev",
    "VideoJobsTableName": "video-editing-platform-video-jobs-dev"
  }
}
```

**Time**: < 5 seconds

### `show-outputs.sh`

**Purpose**: Display CDK stack outputs in terminal

**Usage**:
```bash
cd cdk
./scripts/show-outputs.sh [environment]
```

**Arguments**:
- `environment` (optional): Stack environment (`dev` or `prod`). Default: `dev`

**What it does**:
1. Queries CloudFormation for stack outputs
2. Displays formatted output in terminal

**Time**: < 5 seconds

---

## Deployment Workflows

### First-Time Deployment

```bash
# 1. Bootstrap CDK (one-time)
cd cdk
npm run bootstrap

# 2. Install dependencies
npm install
cd ../frontend
npm install

# 3. Deploy everything
cd ..
./scripts/deploy-frontend.sh dev
```

### Update Frontend Only

```bash
# Make changes to frontend code
cd frontend/src
# ... edit files ...

# Rebuild and deploy
cd ../..
./scripts/deploy-frontend.sh dev
```

### Update Lambda Functions Only

```bash
# Make changes to Lambda code
cd lambda/analyze
# ... edit files ...

# Deploy
cd ../../cdk
npm run build
npm run deploy
```

### Update Infrastructure Only

```bash
# Make changes to CDK code
cd cdk/lib
# ... edit files ...

# Deploy
cd ..
npm run build
npm run deploy
```

---

## Environment Variables

### CDK Context Variables

Set in `cdk/cdk.json`:

```json
{
  "context": {
    "projectName": "video-editing-platform",
    "environment": "dev",
    "videoRetentionDays": 30,
    "maxVideoSizeGB": 5
  }
}
```

### Frontend Environment Variables

Set automatically by build script from CDK outputs:

- `REACT_APP_API_ENDPOINT`: API Gateway URL
- `REACT_APP_AWS_REGION`: AWS region
- `REACT_APP_MAX_VIDEO_SIZE_GB`: Max video size
- `REACT_APP_STATUS_POLLING_INTERVAL_MS`: Polling interval
- `REACT_APP_SUPPORTED_VIDEO_FORMATS`: Supported formats

Can be overridden in `frontend/.env.local` for local development.

---

## Troubleshooting

### Script Permission Denied

**Error**: `Permission denied: ./scripts/deploy-frontend.sh`

**Solution**:
```bash
chmod +x scripts/deploy-frontend.sh
chmod +x frontend/scripts/build-with-config.sh
chmod +x cdk/scripts/*.sh
```

### CDK Outputs Not Found

**Error**: `CDK outputs file not found`

**Solution**: This is normal for first deployment. The script will continue with default values.

After first deployment, run:
```bash
cd cdk
npm run export-outputs
```

### Build Fails - API Endpoint Not Set

**Error**: Frontend build completes but API calls fail

**Solution**:
1. Ensure CDK stack is deployed first
2. Export outputs: `cd cdk && npm run export-outputs`
3. Rebuild frontend: `cd ../frontend && npm run build:deploy`
4. Redeploy: `cd ../cdk && npm run deploy`

### CloudFront Cache Not Invalidated

**Issue**: Frontend changes not visible after deployment

**Solution**: The BucketDeployment construct automatically invalidates cache. If issues persist:

```bash
# Get distribution ID
aws cloudfront list-distributions --query "DistributionList.Items[?Comment=='CloudFront distribution for video-editing-platform frontend'].Id" --output text

# Manual invalidation
aws cloudfront create-invalidation --distribution-id DISTRIBUTION_ID --paths "/*"
```

### Node.js Version Mismatch

**Error**: Build fails with Node.js version error

**Solution**: Ensure Node.js 18.x or later:
```bash
node --version
# If < 18, install newer version
```

---

## Best Practices

### Development Workflow

1. **Make changes** in feature branch
2. **Test locally**: `cd frontend && npm start`
3. **Build**: `npm run build:deploy`
4. **Deploy to dev**: `./scripts/deploy-frontend.sh dev`
5. **Test in dev environment**
6. **Merge to main** and deploy to prod

### Production Deployment

1. **Review changes**: `cd cdk && npm run diff:prod`
2. **Deploy with approval**: `./scripts/deploy-frontend.sh prod`
3. **Monitor CloudWatch** for errors
4. **Test critical paths**
5. **Monitor costs** in Cost Explorer

### Rollback Strategy

If deployment fails or introduces issues:

1. **Revert code changes** in Git
2. **Rebuild**: `cd frontend && npm run build:deploy`
3. **Redeploy**: `cd ../cdk && npm run deploy`

For infrastructure issues:
```bash
cd cdk
npm run destroy:dev  # Careful! Deletes all resources
npm run deploy:dev   # Redeploy from scratch
```

---

## Script Maintenance

### Adding New Scripts

1. Create script in appropriate directory
2. Make executable: `chmod +x script.sh`
3. Add documentation to this README
4. Test in dev environment
5. Update main DEPLOYMENT.md if needed

### Modifying Existing Scripts

1. Test changes in dev environment
2. Update documentation
3. Ensure backward compatibility
4. Update version comments in script

---

## Support

For issues with deployment scripts:

1. Check script output for error messages
2. Verify AWS credentials: `aws sts get-caller-identity`
3. Check CloudFormation events in AWS Console
4. Review CloudWatch Logs for Lambda errors
5. Consult main DEPLOYMENT.md for detailed troubleshooting

---

## Script Dependencies

### Required Tools

- **bash**: Shell interpreter
- **node**: JavaScript runtime (v18+)
- **npm**: Package manager
- **aws-cli**: AWS command-line interface (v2+)
- **cdk**: AWS CDK CLI

### Verify Installation

```bash
bash --version
node --version
npm --version
aws --version
cdk --version
```

All scripts assume these tools are available in PATH.
