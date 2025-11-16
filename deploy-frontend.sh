#!/bin/bash

# Frontend Deployment Script
# Builds and deploys the React frontend to S3 with correct Content-Types

set -e

BUCKET="video-editing-platform-frontend-993602015689-dev"
REGION="us-west-2"
FRONTEND_DIR="video-editing-platform/frontend"

echo "========================================="
echo "Frontend Deployment Script"
echo "========================================="
echo ""

# Step 1: Build frontend
echo "Step 1: Building React frontend..."
cd $FRONTEND_DIR
npm run build

if [ $? -ne 0 ]; then
  echo "❌ Build failed!"
  exit 1
fi

echo "✅ Build successful!"
echo ""

# Step 2: Deploy to S3
echo "Step 2: Deploying to S3..."
aws s3 sync build/ s3://$BUCKET/ \
  --delete \
  --region $REGION

if [ $? -ne 0 ]; then
  echo "❌ S3 deployment failed!"
  exit 1
fi

echo "✅ S3 deployment successful!"
echo ""

# Step 3: Fix Content-Types
echo "Step 3: Fixing Content-Types..."
cd ../..

# Fix CSS files
aws s3 cp s3://$BUCKET/ s3://$BUCKET/ \
  --recursive \
  --exclude "*" \
  --include "*.css" \
  --content-type "text/css" \
  --metadata-directive REPLACE \
  --region $REGION

# Fix JS files
aws s3 cp s3://$BUCKET/ s3://$BUCKET/ \
  --recursive \
  --exclude "*" \
  --include "*.js" \
  --content-type "application/javascript" \
  --metadata-directive REPLACE \
  --region $REGION

# Fix JSON files
aws s3 cp s3://$BUCKET/ s3://$BUCKET/ \
  --recursive \
  --exclude "*" \
  --include "*.json" \
  --content-type "application/json" \
  --metadata-directive REPLACE \
  --region $REGION

# Fix HTML files
aws s3 cp s3://$BUCKET/ s3://$BUCKET/ \
  --recursive \
  --exclude "*" \
  --include "*.html" \
  --content-type "text/html" \
  --metadata-directive REPLACE \
  --region $REGION

echo "✅ Content-Types fixed!"
echo ""

# Step 4: Invalidate CloudFront cache
echo "Step 4: Invalidating CloudFront cache..."
DISTRIBUTION_ID=$(aws cloudfront list-distributions --region $REGION \
  --query "DistributionList.Items[?contains(Origins.Items[0].DomainName, 'video-editing-platform-frontend')].Id" \
  --output text)

if [ -n "$DISTRIBUTION_ID" ]; then
  aws cloudfront create-invalidation \
    --distribution-id $DISTRIBUTION_ID \
    --paths "/*" \
    --region $REGION
  echo "✅ CloudFront cache invalidation created!"
else
  echo "⚠️  Warning: Could not find CloudFront distribution"
fi

echo ""
echo "========================================="
echo "🎉 Deployment Complete!"
echo "========================================="
echo ""
echo "CloudFront URL: https://d2ifp4dzknudks.cloudfront.net"
echo ""
echo "⏳ Please wait 1-2 minutes for CloudFront cache to clear,"
echo "   then refresh your browser (Cmd+Shift+R or Ctrl+Shift+R)"
echo ""
