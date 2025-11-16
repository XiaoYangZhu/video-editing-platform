#!/bin/bash

# Video Intelligent Editing Platform - Export Stack Outputs
# This script exports stack outputs to a JSON file and .env file

set -e

# Colors for output
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Default environment
ENVIRONMENT=${1:-dev}
PROJECT_NAME="video-editing-platform"
STACK_NAME="${PROJECT_NAME}-${ENVIRONMENT}"
OUTPUT_DIR="./outputs"

echo -e "${GREEN}Exporting stack outputs for ${STACK_NAME}...${NC}"
echo ""

# Create output directory
mkdir -p ${OUTPUT_DIR}

# Check if stack exists
if ! aws cloudformation describe-stacks --stack-name ${STACK_NAME} >/dev/null 2>&1; then
    echo -e "${RED}✗ Stack '${STACK_NAME}' not found${NC}"
    exit 1
fi

# Export to JSON
JSON_FILE="${OUTPUT_DIR}/${STACK_NAME}-outputs.json"
aws cloudformation describe-stacks \
  --stack-name ${STACK_NAME} \
  --query 'Stacks[0].Outputs' \
  --output json > ${JSON_FILE}

echo -e "${GREEN}✓ Exported to JSON: ${JSON_FILE}${NC}"

# Export to .env format for frontend
ENV_FILE="${OUTPUT_DIR}/${STACK_NAME}-frontend.env"
OUTPUTS=$(cat ${JSON_FILE})

API_ENDPOINT=$(echo $OUTPUTS | jq -r '.[] | select(.OutputKey=="ApiEndpoint") | .OutputValue')
AWS_REGION=$(aws configure get region)

cat > ${ENV_FILE} << EOF
# Frontend Environment Variables
# Generated on $(date)
# Stack: ${STACK_NAME}

REACT_APP_API_ENDPOINT=${API_ENDPOINT}
REACT_APP_AWS_REGION=${AWS_REGION}
EOF

echo -e "${GREEN}✓ Exported frontend config: ${ENV_FILE}${NC}"

# Export to shell script format
SHELL_FILE="${OUTPUT_DIR}/${STACK_NAME}-exports.sh"

cat > ${SHELL_FILE} << 'EOF'
#!/bin/bash
# Stack Outputs as Environment Variables
# Source this file: source ./outputs/video-editing-platform-dev-exports.sh

EOF

echo $OUTPUTS | jq -r '.[] | "export \(.OutputKey)=\"\(.OutputValue)\""' >> ${SHELL_FILE}

chmod +x ${SHELL_FILE}

echo -e "${GREEN}✓ Exported shell variables: ${SHELL_FILE}${NC}"

# Create summary file
SUMMARY_FILE="${OUTPUT_DIR}/${STACK_NAME}-summary.txt"

cat > ${SUMMARY_FILE} << EOF
Video Intelligent Editing Platform - Deployment Summary
========================================
Stack: ${STACK_NAME}
Generated: $(date)
Region: ${AWS_REGION}

ESSENTIAL ENDPOINTS
========================================
Frontend URL: $(echo $OUTPUTS | jq -r '.[] | select(.OutputKey=="CloudFrontDistributionUrl") | .OutputValue')
API Endpoint: ${API_ENDPOINT}

STORAGE RESOURCES
========================================
Video Bucket: $(echo $OUTPUTS | jq -r '.[] | select(.OutputKey=="VideoBucketName") | .OutputValue')
Frontend Bucket: $(echo $OUTPUTS | jq -r '.[] | select(.OutputKey=="FrontendBucketName") | .OutputValue')
DynamoDB Table: $(echo $OUTPUTS | jq -r '.[] | select(.OutputKey=="VideoJobsTableName") | .OutputValue')

CLOUDFRONT
========================================
Distribution ID: $(echo $OUTPUTS | jq -r '.[] | select(.OutputKey=="CloudFrontDistributionId") | .OutputValue')
Domain Name: $(echo $OUTPUTS | jq -r '.[] | select(.OutputKey=="CloudFrontDistributionDomainName") | .OutputValue')

LAMBDA FUNCTIONS
========================================
Upload: $(echo $OUTPUTS | jq -r '.[] | select(.OutputKey=="UploadLambdaArn") | .OutputValue')
Analysis: $(echo $OUTPUTS | jq -r '.[] | select(.OutputKey=="AnalysisLambdaArn") | .OutputValue')
Extract: $(echo $OUTPUTS | jq -r '.[] | select(.OutputKey=="ExtractLambdaArn") | .OutputValue')
Synthesize: $(echo $OUTPUTS | jq -r '.[] | select(.OutputKey=="SynthesizeLambdaArn") | .OutputValue')
Status: $(echo $OUTPUTS | jq -r '.[] | select(.OutputKey=="StatusLambdaArn") | .OutputValue')

NEXT STEPS
========================================
1. Copy frontend config:
   cp ${OUTPUT_DIR}/${STACK_NAME}-frontend.env ../frontend/.env.local

2. Build and deploy frontend:
   cd ../frontend && npm install && npm run build

3. Access the application:
   Open the Frontend URL in your browser

4. View logs:
   aws logs tail /aws/lambda/${PROJECT_NAME}-${ENVIRONMENT}-UploadLambda --follow
EOF

echo -e "${GREEN}✓ Created summary: ${SUMMARY_FILE}${NC}"

echo ""
echo -e "${YELLOW}Files created in ${OUTPUT_DIR}/:${NC}"
echo "  - ${STACK_NAME}-outputs.json (raw JSON)"
echo "  - ${STACK_NAME}-frontend.env (frontend config)"
echo "  - ${STACK_NAME}-exports.sh (shell variables)"
echo "  - ${STACK_NAME}-summary.txt (human-readable summary)"
echo ""
echo -e "${GREEN}To use frontend config:${NC}"
echo "  cp ${OUTPUT_DIR}/${STACK_NAME}-frontend.env ../frontend/.env.local"
echo ""
