#!/bin/bash

# Complete deployment script for frontend
# This script:
# 1. Exports CDK outputs
# 2. Builds the frontend with configuration
# 3. Deploys the CDK stack (which includes frontend deployment)

set -e

echo "🚀 Starting frontend deployment process..."
echo ""

# Get the directory of this script
SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
CDK_DIR="$PROJECT_ROOT/cdk"
FRONTEND_DIR="$PROJECT_ROOT/frontend"

# Parse environment argument (default to dev)
ENVIRONMENT="${1:-dev}"

echo "📋 Deployment Configuration:"
echo "   - Environment: $ENVIRONMENT"
echo "   - Project Root: $PROJECT_ROOT"
echo "   - CDK Directory: $CDK_DIR"
echo "   - Frontend Directory: $FRONTEND_DIR"
echo ""

# Step 1: Export CDK outputs (if stack already exists)
echo "📤 Step 1: Exporting CDK outputs..."
if [ -f "$CDK_DIR/scripts/export-outputs.sh" ]; then
    "$CDK_DIR/scripts/export-outputs.sh" "$ENVIRONMENT" || echo "⚠️  CDK outputs not available (first deployment?)"
else
    echo "⚠️  Export script not found, skipping..."
fi
echo ""

# Step 2: Build frontend with configuration
echo "🔨 Step 2: Building frontend..."
if [ -f "$FRONTEND_DIR/scripts/build-with-config.sh" ]; then
    "$FRONTEND_DIR/scripts/build-with-config.sh"
else
    echo "⚠️  Build script not found, using default build..."
    cd "$FRONTEND_DIR"
    npm run build
fi
echo ""

# Step 3: Deploy CDK stack (includes frontend deployment)
echo "☁️  Step 3: Deploying CDK stack..."
cd "$CDK_DIR"

if [ "$ENVIRONMENT" = "prod" ]; then
    echo "🔐 Production deployment - approval required for security changes"
    npm run deploy:prod
else
    echo "🔧 Development deployment - no approval required"
    npm run deploy:dev
fi
echo ""

# Step 4: Export outputs after deployment
echo "📤 Step 4: Exporting updated CDK outputs..."
"$CDK_DIR/scripts/export-outputs.sh" "$ENVIRONMENT"
echo ""

# Step 5: Display deployment information
echo "✅ Deployment completed successfully!"
echo ""
echo "📊 Deployment Summary:"
echo "   - Environment: $ENVIRONMENT"
echo "   - Frontend Build: $FRONTEND_DIR/build"
echo "   - CDK Outputs: $CDK_DIR/cdk-outputs.json"
echo ""

# Display CloudFront URL
if [ -f "$CDK_DIR/cdk-outputs.json" ]; then
    CLOUDFRONT_URL=$(node -p "
        const outputs = require('$CDK_DIR/cdk-outputs.json');
        const stackName = Object.keys(outputs)[0];
        outputs[stackName]?.CloudFrontDistributionUrl || 'Not found';
    ")
    
    API_ENDPOINT=$(node -p "
        const outputs = require('$CDK_DIR/cdk-outputs.json');
        const stackName = Object.keys(outputs)[0];
        outputs[stackName]?.ApiEndpoint || 'Not found';
    ")
    
    echo "🌐 Access your application:"
    echo "   - Frontend URL: $CLOUDFRONT_URL"
    echo "   - API Endpoint: $API_ENDPOINT"
    echo ""
    echo "⏳ Note: CloudFront distribution may take 5-10 minutes to fully propagate"
fi

echo ""
echo "🎉 Frontend deployment complete!"
