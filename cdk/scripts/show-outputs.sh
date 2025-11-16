#!/bin/bash

# Video Intelligent Editing Platform - Show Stack Outputs
# This script displays stack outputs in a user-friendly format

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
CYAN='\033[0;36m'
NC='\033[0m' # No Color

# Default environment
ENVIRONMENT=${1:-dev}
PROJECT_NAME="video-editing-platform"
STACK_NAME="${PROJECT_NAME}-${ENVIRONMENT}"

echo -e "${GREEN}========================================${NC}"
echo -e "${GREEN}Stack Outputs${NC}"
echo -e "${GREEN}========================================${NC}"
echo ""
echo -e "Stack: ${YELLOW}${STACK_NAME}${NC}"
echo ""

# Check if stack exists
if ! aws cloudformation describe-stacks --stack-name ${STACK_NAME} >/dev/null 2>&1; then
    echo -e "${RED}✗ Stack '${STACK_NAME}' not found${NC}"
    echo ""
    echo "Available stacks:"
    aws cloudformation list-stacks --stack-status-filter CREATE_COMPLETE UPDATE_COMPLETE --query 'StackSummaries[?contains(StackName, `video-editing-platform`)].StackName' --output table
    exit 1
fi

# Get stack outputs
OUTPUTS=$(aws cloudformation describe-stacks --stack-name ${STACK_NAME} --query 'Stacks[0].Outputs' --output json)

# Parse and display outputs
echo -e "${CYAN}=== Essential Endpoints ===${NC}"
echo ""

API_ENDPOINT=$(echo $OUTPUTS | jq -r '.[] | select(.OutputKey=="ApiEndpoint") | .OutputValue')
CLOUDFRONT_URL=$(echo $OUTPUTS | jq -r '.[] | select(.OutputKey=="CloudFrontDistributionUrl") | .OutputValue')

echo -e "${BLUE}Frontend URL:${NC}"
echo -e "  ${GREEN}${CLOUDFRONT_URL}${NC}"
echo ""

echo -e "${BLUE}API Endpoint:${NC}"
echo -e "  ${GREEN}${API_ENDPOINT}${NC}"
echo ""

echo -e "${CYAN}=== Storage Resources ===${NC}"
echo ""

VIDEO_BUCKET=$(echo $OUTPUTS | jq -r '.[] | select(.OutputKey=="VideoBucketName") | .OutputValue')
FRONTEND_BUCKET=$(echo $OUTPUTS | jq -r '.[] | select(.OutputKey=="FrontendBucketName") | .OutputValue')
DYNAMODB_TABLE=$(echo $OUTPUTS | jq -r '.[] | select(.OutputKey=="VideoJobsTableName") | .OutputValue')

echo -e "${BLUE}Video Bucket:${NC}"
echo -e "  ${VIDEO_BUCKET}"
echo ""

echo -e "${BLUE}Frontend Bucket:${NC}"
echo -e "  ${FRONTEND_BUCKET}"
echo ""

echo -e "${BLUE}DynamoDB Table:${NC}"
echo -e "  ${DYNAMODB_TABLE}"
echo ""

echo -e "${CYAN}=== CloudFront Distribution ===${NC}"
echo ""

CLOUDFRONT_ID=$(echo $OUTPUTS | jq -r '.[] | select(.OutputKey=="CloudFrontDistributionId") | .OutputValue')
CLOUDFRONT_DOMAIN=$(echo $OUTPUTS | jq -r '.[] | select(.OutputKey=="CloudFrontDistributionDomainName") | .OutputValue')

echo -e "${BLUE}Distribution ID:${NC}"
echo -e "  ${CLOUDFRONT_ID}"
echo ""

echo -e "${BLUE}Distribution Domain:${NC}"
echo -e "  ${CLOUDFRONT_DOMAIN}"
echo ""

echo -e "${CYAN}=== Lambda Functions ===${NC}"
echo ""

UPLOAD_LAMBDA=$(echo $OUTPUTS | jq -r '.[] | select(.OutputKey=="UploadLambdaArn") | .OutputValue')
ANALYSIS_LAMBDA=$(echo $OUTPUTS | jq -r '.[] | select(.OutputKey=="AnalysisLambdaArn") | .OutputValue')
EXTRACT_LAMBDA=$(echo $OUTPUTS | jq -r '.[] | select(.OutputKey=="ExtractLambdaArn") | .OutputValue')
SYNTHESIZE_LAMBDA=$(echo $OUTPUTS | jq -r '.[] | select(.OutputKey=="SynthesizeLambdaArn") | .OutputValue')
STATUS_LAMBDA=$(echo $OUTPUTS | jq -r '.[] | select(.OutputKey=="StatusLambdaArn") | .OutputValue')

echo -e "${BLUE}Upload Lambda:${NC}"
echo -e "  ${UPLOAD_LAMBDA}"
echo ""

echo -e "${BLUE}Analysis Lambda:${NC}"
echo -e "  ${ANALYSIS_LAMBDA}"
echo ""

echo -e "${BLUE}Extract Lambda:${NC}"
echo -e "  ${EXTRACT_LAMBDA}"
echo ""

echo -e "${BLUE}Synthesize Lambda:${NC}"
echo -e "  ${SYNTHESIZE_LAMBDA}"
echo ""

echo -e "${BLUE}Status Lambda:${NC}"
echo -e "  ${STATUS_LAMBDA}"
echo ""

echo -e "${CYAN}=== Configuration ===${NC}"
echo ""

PROJECT=$(echo $OUTPUTS | jq -r '.[] | select(.OutputKey=="ProjectName") | .OutputValue')
ENV=$(echo $OUTPUTS | jq -r '.[] | select(.OutputKey=="Environment") | .OutputValue')
RETENTION=$(echo $OUTPUTS | jq -r '.[] | select(.OutputKey=="VideoRetentionDays") | .OutputValue')
MAX_SIZE=$(echo $OUTPUTS | jq -r '.[] | select(.OutputKey=="MaxVideoSizeGB") | .OutputValue')

echo -e "${BLUE}Project Name:${NC} ${PROJECT}"
echo -e "${BLUE}Environment:${NC} ${ENV}"
echo -e "${BLUE}Video Retention:${NC} ${RETENTION} days"
echo -e "${BLUE}Max Video Size:${NC} ${MAX_SIZE} GB"
echo ""

echo -e "${GREEN}========================================${NC}"
echo -e "${GREEN}Frontend Configuration${NC}"
echo -e "${GREEN}========================================${NC}"
echo ""
echo -e "Add these values to ${YELLOW}frontend/.env.local${NC}:"
echo ""
echo -e "${CYAN}REACT_APP_API_ENDPOINT=${NC}${API_ENDPOINT}"
echo -e "${CYAN}REACT_APP_AWS_REGION=${NC}$(aws configure get region)"
echo ""

echo -e "${GREEN}========================================${NC}"
echo -e "${GREEN}Quick Commands${NC}"
echo -e "${GREEN}========================================${NC}"
echo ""
echo -e "${YELLOW}View CloudWatch Logs:${NC}"
echo -e "  aws logs tail /aws/lambda/${PROJECT_NAME}-${ENVIRONMENT}-UploadLambda --follow"
echo ""
echo -e "${YELLOW}Invalidate CloudFront Cache:${NC}"
echo -e "  aws cloudfront create-invalidation --distribution-id ${CLOUDFRONT_ID} --paths '/*'"
echo ""
echo -e "${YELLOW}List S3 Videos:${NC}"
echo -e "  aws s3 ls s3://${VIDEO_BUCKET}/"
echo ""
echo -e "${YELLOW}Query DynamoDB:${NC}"
echo -e "  aws dynamodb scan --table-name ${DYNAMODB_TABLE} --max-items 10"
echo ""
