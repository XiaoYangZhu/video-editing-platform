# CDK Deployment Scripts Reference

This document provides a quick reference for all available deployment scripts and npm commands.

## Quick Start

```bash
# First-time setup
./scripts/bootstrap.sh
./scripts/deploy.sh dev

# View outputs
npm run outputs
```

## Available Scripts

### Bootstrap Scripts

#### `./scripts/bootstrap.sh`
Bootstraps your AWS account for CDK deployments. Run this once per account/region.

**Usage:**
```bash
./scripts/bootstrap.sh
```

**What it does:**
- Checks AWS credentials
- Confirms account and region
- Runs `cdk bootstrap`
- Creates CDK toolkit stack

**When to use:**
- First time deploying CDK in an account/region
- After switching to a new AWS account
- If you see "toolkit stack must be deployed" errors

---

### Deployment Scripts

#### `./scripts/deploy.sh [environment]`
Automated deployment with pre-flight checks.

**Usage:**
```bash
./scripts/deploy.sh dev      # Deploy to development
./scripts/deploy.sh staging  # Deploy to staging
./scripts/deploy.sh prod     # Deploy to production
```

**What it does:**
- Checks prerequisites (Node.js, AWS CLI, CDK CLI)
- Verifies AWS credentials
- Checks Bedrock access
- Installs dependencies
- Builds TypeScript
- Synthesizes CloudFormation template
- Deploys to AWS

**Pre-flight checks:**
- ✓ Node.js installed
- ✓ npm installed
- ✓ AWS CLI installed
- ✓ CDK CLI installed
- ✓ AWS credentials configured
- ✓ Bedrock accessible

---

### Output Scripts

#### `./scripts/show-outputs.sh [environment]`
Displays stack outputs in a user-friendly format.

**Usage:**
```bash
./scripts/show-outputs.sh dev   # Show dev outputs
./scripts/show-outputs.sh prod  # Show prod outputs
```

**What it displays:**
- Essential endpoints (Frontend URL, API endpoint)
- Storage resources (S3 buckets, DynamoDB table)
- CloudFront distribution details
- Lambda function ARNs
- Configuration values
- Frontend environment variables
- Quick commands for common tasks

**Example output:**
```
========================================
Stack Outputs
========================================
Stack: video-editing-platform-dev

=== Essential Endpoints ===

Frontend URL:
  https://xxxxx.cloudfront.net

API Endpoint:
  https://xxxxx.execute-api.us-east-1.amazonaws.com/dev

=== Storage Resources ===

Video Bucket:
  video-editing-platform-videos-123456789012-dev

...
```

#### `./scripts/export-outputs.sh [environment]`
Exports stack outputs to multiple file formats.

**Usage:**
```bash
./scripts/export-outputs.sh dev   # Export dev outputs
./scripts/export-outputs.sh prod  # Export prod outputs
```

**What it creates:**
- `outputs/{stack}-outputs.json` - Raw JSON format
- `outputs/{stack}-frontend.env` - Frontend environment variables
- `outputs/{stack}-exports.sh` - Shell environment variables
- `outputs/{stack}-summary.txt` - Human-readable summary

**Use cases:**
- Automated CI/CD pipelines
- Frontend configuration
- Documentation
- Backup of deployment info

**Example:**
```bash
# Export outputs
npm run export-outputs:dev

# Copy to frontend
cp outputs/video-editing-platform-dev-frontend.env ../frontend/.env.local

# Source in shell
source outputs/video-editing-platform-dev-exports.sh
echo $ApiEndpoint
```

---

## NPM Scripts

### Build & Compile

```bash
npm run build          # Compile TypeScript to JavaScript
npm run watch          # Watch for changes and compile
npm test               # Run unit tests
```

### Deployment

```bash
npm run deploy         # Deploy all stacks (default environment)
npm run deploy:dev     # Deploy to development
npm run deploy:prod    # Deploy to production (requires approval)
```

### Stack Management

```bash
npm run synth          # Synthesize CloudFormation template
npm run synth:dev      # Synthesize for development
npm run synth:prod     # Synthesize for production

npm run diff           # Compare deployed vs current state
npm run diff:dev       # Diff for development
npm run diff:prod      # Diff for production

npm run list           # List all stacks
```

### Outputs

```bash
npm run outputs        # Show outputs (dev)
npm run outputs:dev    # Show outputs (dev)
npm run outputs:prod   # Show outputs (prod)

npm run export-outputs      # Export outputs (dev)
npm run export-outputs:dev  # Export outputs (dev)
npm run export-outputs:prod # Export outputs (prod)
```

### Cleanup

```bash
npm run destroy        # Destroy all stacks (default)
npm run destroy:dev    # Destroy development
npm run destroy:prod   # Destroy production
```

### Bootstrap

```bash
npm run bootstrap      # Bootstrap CDK
```

---

## Common Workflows

### First-Time Deployment

```bash
# 1. Bootstrap CDK
./scripts/bootstrap.sh

# 2. Deploy infrastructure
./scripts/deploy.sh dev

# 3. View outputs
npm run outputs

# 4. Export frontend config
npm run export-outputs
cp outputs/video-editing-platform-dev-frontend.env ../frontend/.env.local
```

### Update Deployment

```bash
# 1. Make changes to CDK code
# 2. Build
npm run build

# 3. Preview changes
npm run diff:dev

# 4. Deploy
npm run deploy:dev

# 5. Verify
npm run outputs
```

### Deploy to Production

```bash
# 1. Test in dev first
npm run deploy:dev

# 2. Review changes for prod
npm run diff:prod

# 3. Deploy to prod (requires manual approval)
npm run deploy:prod

# 4. Verify
npm run outputs:prod
```

### View Deployment Info

```bash
# Quick view in terminal
npm run outputs

# Export to files
npm run export-outputs

# View specific output
aws cloudformation describe-stacks \
  --stack-name video-editing-platform-dev \
  --query 'Stacks[0].Outputs[?OutputKey==`ApiEndpoint`].OutputValue' \
  --output text
```

### Troubleshooting

```bash
# View CloudFormation events
aws cloudformation describe-stack-events \
  --stack-name video-editing-platform-dev \
  --max-items 20

# Check Lambda logs
aws logs tail /aws/lambda/video-editing-platform-dev-UploadLambda --follow

# Verify stack status
aws cloudformation describe-stacks \
  --stack-name video-editing-platform-dev \
  --query 'Stacks[0].StackStatus'

# List all resources
aws cloudformation list-stack-resources \
  --stack-name video-editing-platform-dev
```

### Cleanup

```bash
# Destroy development environment
npm run destroy:dev

# Destroy production environment
npm run destroy:prod

# Clean build artifacts
rm -rf node_modules cdk.out outputs
npm install
```

---

## Environment Variables

### CDK Context Variables

Set in `cdk.json`:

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

Override at runtime:

```bash
npm run deploy -- --context environment=staging --context videoRetentionDays=14
```

### AWS Environment Variables

```bash
export AWS_PROFILE=my-profile
export AWS_REGION=us-east-1
export CDK_DEFAULT_ACCOUNT=123456789012
export CDK_DEFAULT_REGION=us-east-1
```

---

## Script Permissions

All scripts should be executable. If you encounter permission errors:

```bash
chmod +x scripts/*.sh
```

---

## Dependencies

### Required Tools

- **Node.js**: 18.x or later
- **npm**: Comes with Node.js
- **AWS CLI**: Version 2.x
- **CDK CLI**: `npm install -g aws-cdk`
- **jq**: For JSON parsing in scripts (optional but recommended)

### Install jq (for output scripts)

**macOS:**
```bash
brew install jq
```

**Linux:**
```bash
sudo apt-get install jq  # Debian/Ubuntu
sudo yum install jq      # RHEL/CentOS
```

**Windows:**
Download from https://stedolan.github.io/jq/download/

---

## Tips & Best Practices

1. **Always run `npm run diff` before deploying to production**
2. **Use environment-specific scripts** (`deploy:dev`, `deploy:prod`)
3. **Export outputs after deployment** for documentation
4. **Test in dev environment first** before deploying to prod
5. **Review CloudFormation changeset** before confirming
6. **Keep outputs directory** in version control (add to .gitignore)
7. **Use bootstrap script** for first-time setup
8. **Monitor CloudWatch logs** during deployment
9. **Save output values** immediately after deployment
10. **Document any manual changes** made outside CDK

---

## Troubleshooting Scripts

### Script not found

```bash
# Ensure you're in the cdk directory
cd video-editing-platform/cdk

# Check script exists
ls -la scripts/

# Make executable
chmod +x scripts/*.sh
```

### Permission denied

```bash
chmod +x scripts/deploy.sh
./scripts/deploy.sh dev
```

### AWS credentials not found

```bash
aws configure
aws sts get-caller-identity
```

### jq not found

Output scripts use `jq` for JSON parsing. Install it or use raw AWS CLI commands:

```bash
# Without jq
aws cloudformation describe-stacks \
  --stack-name video-editing-platform-dev \
  --query 'Stacks[0].Outputs'
```

---

## Additional Resources

- [AWS CDK Documentation](https://docs.aws.amazon.com/cdk/)
- [CDK TypeScript Reference](https://docs.aws.amazon.com/cdk/api/v2/docs/aws-construct-library.html)
- [CloudFormation Documentation](https://docs.aws.amazon.com/cloudformation/)
- [Project README](../README.md)
- [Deployment Guide](../DEPLOYMENT.md)
