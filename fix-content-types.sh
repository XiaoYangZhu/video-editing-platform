#!/bin/bash

# Fix Content-Type for S3 files
# This script ensures all files have the correct MIME types

BUCKET="video-editing-platform-frontend-993602015689-dev"
REGION="us-west-2"

echo "Fixing Content-Type for files in S3 bucket: $BUCKET"

# Fix CSS files
echo "Fixing CSS files..."
aws s3 cp s3://$BUCKET/ s3://$BUCKET/ \
  --recursive \
  --exclude "*" \
  --include "*.css" \
  --content-type "text/css" \
  --metadata-directive REPLACE \
  --region $REGION

# Fix CSS map files
echo "Fixing CSS map files..."
aws s3 cp s3://$BUCKET/ s3://$BUCKET/ \
  --recursive \
  --exclude "*" \
  --include "*.css.map" \
  --content-type "application/json" \
  --metadata-directive REPLACE \
  --region $REGION

# Fix JS files
echo "Fixing JS files..."
aws s3 cp s3://$BUCKET/ s3://$BUCKET/ \
  --recursive \
  --exclude "*" \
  --include "*.js" \
  --content-type "application/javascript" \
  --metadata-directive REPLACE \
  --region $REGION

# Fix JS map files
echo "Fixing JS map files..."
aws s3 cp s3://$BUCKET/ s3://$BUCKET/ \
  --recursive \
  --exclude "*" \
  --include "*.js.map" \
  --content-type "application/json" \
  --metadata-directive REPLACE \
  --region $REGION

# Fix HTML files
echo "Fixing HTML files..."
aws s3 cp s3://$BUCKET/ s3://$BUCKET/ \
  --recursive \
  --exclude "*" \
  --include "*.html" \
  --content-type "text/html" \
  --metadata-directive REPLACE \
  --region $REGION

# Fix JSON files
echo "Fixing JSON files..."
aws s3 cp s3://$BUCKET/ s3://$BUCKET/ \
  --recursive \
  --exclude "*" \
  --include "*.json" \
  --content-type "application/json" \
  --metadata-directive REPLACE \
  --region $REGION

echo "Content-Type fixes complete!"

# Get CloudFront distribution ID
DISTRIBUTION_ID=$(aws cloudfront list-distributions --region $REGION \
  --query "DistributionList.Items[?contains(Origins.Items[0].DomainName, 'video-editing-platform-frontend')].Id" \
  --output text)

if [ -n "$DISTRIBUTION_ID" ]; then
  echo "Creating CloudFront invalidation for distribution: $DISTRIBUTION_ID"
  aws cloudfront create-invalidation \
    --distribution-id $DISTRIBUTION_ID \
    --paths "/*" \
    --region $REGION
  echo "CloudFront cache invalidation created!"
else
  echo "Warning: Could not find CloudFront distribution"
fi

echo "Done! Please wait 1-2 minutes for CloudFront cache to clear."
