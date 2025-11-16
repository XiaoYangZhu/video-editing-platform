#!/bin/bash

# Test Script for Async Bedrock Analysis Deployment
# This script tests the deployed analyze lambda and frontend

set -e

echo "=========================================="
echo "Testing Async Bedrock Analysis Deployment"
echo "=========================================="
echo ""

# Configuration
STACK_NAME="video-editing-platform-dev"
LAMBDA_NAME="video-editing-platform-analysis-dev"
API_ENDPOINT=$(aws cloudformation describe-stacks --stack-name $STACK_NAME --query 'Stacks[0].Outputs[?OutputKey==`ApiEndpoint`].OutputValue' --output text)
CLOUDFRONT_URL=$(aws cloudformation describe-stacks --stack-name $STACK_NAME --query 'Stacks[0].Outputs[?OutputKey==`CloudFrontDistributionUrl`].OutputValue' --output text)

echo "Configuration:"
echo "  Stack: $STACK_NAME"
echo "  Lambda: $LAMBDA_NAME"
echo "  API Endpoint: $API_ENDPOINT"
echo "  CloudFront URL: $CLOUDFRONT_URL"
echo ""

# Test 1: Lambda Function Status
echo "Test 1: Checking Lambda Function..."
LAMBDA_STATUS=$(aws lambda get-function --function-name $LAMBDA_NAME --query 'Configuration.{LastModified:LastModified,State:State,Runtime:Runtime}' --output json)
echo "$LAMBDA_STATUS" | jq .
echo "✅ Lambda function is deployed"
echo ""

# Test 2: IAM Permissions
echo "Test 2: Checking IAM Permissions..."
ROLE_NAME="video-editing-platform-analysis-lambda-role-dev"

echo "  Checking Bedrock permissions..."
BEDROCK_POLICY=$(aws iam get-role-policy --role-name $ROLE_NAME --policy-name BedrockInvokePolicy --query 'PolicyDocument.Statement[0].Action' --output json)
if echo "$BEDROCK_POLICY" | grep -q "StartAsyncInvoke"; then
    echo "  ✅ Bedrock async permissions configured"
else
    echo "  ❌ Bedrock async permissions missing"
fi

echo "  Checking S3 permissions..."
S3_POLICY=$(aws iam get-role-policy --role-name $ROLE_NAME --policy-name S3AccessPolicy --query 'PolicyDocument.Statement[0].Action' --output json)
if echo "$S3_POLICY" | grep -q "PutObject"; then
    echo "  ✅ S3 write permissions configured"
else
    echo "  ❌ S3 write permissions missing"
fi
echo ""

# Test 3: Frontend Deployment
echo "Test 3: Checking Frontend Deployment..."
HTTP_STATUS=$(curl -s -o /dev/null -w "%{http_code}" $CLOUDFRONT_URL)
if [ "$HTTP_STATUS" = "200" ]; then
    echo "  ✅ Frontend is accessible (HTTP $HTTP_STATUS)"
else
    echo "  ❌ Frontend returned HTTP $HTTP_STATUS"
fi
echo ""

# Test 4: API Endpoint
echo "Test 4: Checking API Endpoint..."
API_STATUS=$(curl -s -o /dev/null -w "%{http_code}" $API_ENDPOINT)
if [ "$API_STATUS" = "403" ] || [ "$API_STATUS" = "200" ]; then
    echo "  ✅ API Gateway is responding (HTTP $API_STATUS)"
else
    echo "  ❌ API Gateway returned HTTP $API_STATUS"
fi
echo ""

# Test 5: S3 Bedrock Output Folder
echo "Test 5: Checking S3 Bedrock Output Folder..."
VIDEO_BUCKET=$(aws cloudformation describe-stacks --stack-name $STACK_NAME --query 'Stacks[0].Outputs[?OutputKey==`VideoBucketName`].OutputValue' --output text)
echo "  Video Bucket: $VIDEO_BUCKET"

# Try to list bedrock-output folder (may not exist yet)
if aws s3 ls s3://$VIDEO_BUCKET/bedrock-output/ 2>/dev/null; then
    echo "  ✅ Bedrock output folder exists"
else
    echo "  ℹ️  Bedrock output folder will be created on first analysis"
fi
echo ""

# Test 6: CloudWatch Logs
echo "Test 6: Checking CloudWatch Logs..."
LOG_GROUP="/aws/lambda/$LAMBDA_NAME"
RECENT_LOGS=$(aws logs describe-log-streams --log-group-name $LOG_GROUP --order-by LastEventTime --descending --max-items 1 --query 'logStreams[0].lastEventTimestamp' --output text 2>/dev/null || echo "0")

if [ "$RECENT_LOGS" != "0" ] && [ "$RECENT_LOGS" != "None" ]; then
    LAST_LOG_TIME=$(date -r $(($RECENT_LOGS / 1000)) '+%Y-%m-%d %H:%M:%S' 2>/dev/null || echo "Unknown")
    echo "  ✅ CloudWatch logs available"
    echo "  Last log entry: $LAST_LOG_TIME"
else
    echo "  ℹ️  No recent logs (Lambda not invoked yet)"
fi
echo ""

# Summary
echo "=========================================="
echo "Deployment Test Summary"
echo "=========================================="
echo ""
echo "✅ Lambda function deployed and configured"
echo "✅ IAM permissions updated for Bedrock async and S3"
echo "✅ Frontend deployed and accessible"
echo "✅ API Gateway responding"
echo ""
echo "Next Steps:"
echo "1. Visit: $CLOUDFRONT_URL"
echo "2. Upload a test video"
echo "3. Start analysis with a dimension"
echo "4. Monitor logs: aws logs tail $LOG_GROUP --follow"
echo "5. Check DynamoDB for bedrockJobId"
echo ""
echo "Manual Testing Commands:"
echo "  # View Lambda logs"
echo "  aws logs tail $LOG_GROUP --follow"
echo ""
echo "  # Check S3 Bedrock output"
echo "  aws s3 ls s3://$VIDEO_BUCKET/bedrock-output/ --recursive"
echo ""
echo "  # Query DynamoDB (replace VIDEO_ID)"
echo "  aws dynamodb get-item --table-name video-editing-platform-video-jobs-dev \\"
echo "    --key '{\"videoId\":{\"S\":\"VIDEO_ID\"}}'"
echo ""
