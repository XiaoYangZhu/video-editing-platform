#!/bin/bash

# Build script that configures React app with CDK outputs
# This script reads CDK outputs and injects them into the build

set -e

echo "🔧 Building frontend with production configuration..."

# Get the directory of this script
SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
FRONTEND_DIR="$(dirname "$SCRIPT_DIR")"
CDK_DIR="$FRONTEND_DIR/../cdk"

# Check if CDK outputs file exists
CDK_OUTPUTS_FILE="$CDK_DIR/cdk-outputs.json"

if [ -f "$CDK_OUTPUTS_FILE" ]; then
    echo "✅ Found CDK outputs file: $CDK_OUTPUTS_FILE"
    
    # Extract API endpoint from CDK outputs
    API_ENDPOINT=$(node -p "
        const outputs = require('$CDK_OUTPUTS_FILE');
        const stackName = Object.keys(outputs)[0];
        outputs[stackName]?.ApiEndpoint || '';
    ")
    
    # Extract CloudFront URL from CDK outputs
    CLOUDFRONT_URL=$(node -p "
        const outputs = require('$CDK_OUTPUTS_FILE');
        const stackName = Object.keys(outputs)[0];
        outputs[stackName]?.CloudFrontDistributionUrl || '';
    ")
    
    if [ -n "$API_ENDPOINT" ]; then
        echo "✅ API Endpoint: $API_ENDPOINT"
        export REACT_APP_API_ENDPOINT="$API_ENDPOINT"
    else
        echo "⚠️  Warning: API endpoint not found in CDK outputs"
    fi
    
    if [ -n "$CLOUDFRONT_URL" ]; then
        echo "✅ CloudFront URL: $CLOUDFRONT_URL"
    fi
else
    echo "⚠️  Warning: CDK outputs file not found at $CDK_OUTPUTS_FILE"
    echo "⚠️  Using environment variables from .env file if available"
fi

# Set AWS region (default to us-east-1 if not set)
export REACT_APP_AWS_REGION="${REACT_APP_AWS_REGION:-us-east-1}"

# Set other configuration from environment or defaults
export REACT_APP_MAX_VIDEO_SIZE_GB="${REACT_APP_MAX_VIDEO_SIZE_GB:-5}"
export REACT_APP_STATUS_POLLING_INTERVAL_MS="${REACT_APP_STATUS_POLLING_INTERVAL_MS:-2000}"
export REACT_APP_SUPPORTED_VIDEO_FORMATS="${REACT_APP_SUPPORTED_VIDEO_FORMATS:-video/mp4,video/quicktime,video/x-msvideo}"

# Disable source maps in production for smaller bundle size
export GENERATE_SOURCEMAP=false

# Enable production optimizations
export NODE_ENV=production

echo ""
echo "📦 Building React application..."
echo "   - API Endpoint: ${REACT_APP_API_ENDPOINT:-'Not set'}"
echo "   - AWS Region: $REACT_APP_AWS_REGION"
echo "   - Max Video Size: ${REACT_APP_MAX_VIDEO_SIZE_GB}GB"
echo ""

# Run the build
cd "$FRONTEND_DIR"
npm run build

echo ""
echo "✅ Build completed successfully!"
echo "📁 Build output: $FRONTEND_DIR/build"
echo ""

# Display build size information
if [ -d "$FRONTEND_DIR/build" ]; then
    echo "📊 Build size summary:"
    du -sh "$FRONTEND_DIR/build"
    echo ""
    echo "📄 Main files:"
    find "$FRONTEND_DIR/build/static" -type f -name "*.js" -o -name "*.css" | while read file; do
        size=$(du -h "$file" | cut -f1)
        name=$(basename "$file")
        echo "   - $name: $size"
    done
fi

echo ""
echo "🎉 Frontend build ready for deployment!"
