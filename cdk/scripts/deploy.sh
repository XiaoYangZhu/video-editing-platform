#!/bin/bash

# Video Intelligent Editing Platform - Deployment Script
# This script automates the deployment process with pre-flight checks

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Default environment
ENVIRONMENT=${1:-dev}

echo -e "${GREEN}========================================${NC}"
echo -e "${GREEN}Video Intelligent Editing Platform${NC}"
echo -e "${GREEN}Deployment Script${NC}"
echo -e "${GREEN}========================================${NC}"
echo ""
echo -e "Environment: ${YELLOW}${ENVIRONMENT}${NC}"
echo ""

# Function to check if a command exists
command_exists() {
    command -v "$1" >/dev/null 2>&1
}

# Pre-flight checks
echo -e "${YELLOW}Running pre-flight checks...${NC}"
echo ""

# Check Node.js
if ! command_exists node; then
    echo -e "${RED}✗ Node.js is not installed${NC}"
    echo "Please install Node.js 18.x or later"
    exit 1
fi
NODE_VERSION=$(node --version)
echo -e "${GREEN}✓ Node.js installed: ${NODE_VERSION}${NC}"

# Check npm
if ! command_exists npm; then
    echo -e "${RED}✗ npm is not installed${NC}"
    exit 1
fi
NPM_VERSION=$(npm --version)
echo -e "${GREEN}✓ npm installed: ${NPM_VERSION}${NC}"

# Check AWS CLI
if ! command_exists aws; then
    echo -e "${RED}✗ AWS CLI is not installed${NC}"
    echo "Please install AWS CLI v2"
    exit 1
fi
AWS_VERSION=$(aws --version)
echo -e "${GREEN}✓ AWS CLI installed: ${AWS_VERSION}${NC}"

# Check CDK CLI
if ! command_exists cdk; then
    echo -e "${RED}✗ AWS CDK CLI is not installed${NC}"
    echo "Please install with: npm install -g aws-cdk"
    exit 1
fi
CDK_VERSION=$(cdk --version)
echo -e "${GREEN}✓ AWS CDK CLI installed: ${CDK_VERSION}${NC}"

# Check AWS credentials
echo ""
echo -e "${YELLOW}Checking AWS credentials...${NC}"
if ! aws sts get-caller-identity >/dev/null 2>&1; then
    echo -e "${RED}✗ AWS credentials not configured${NC}"
    echo "Please run: aws configure"
    exit 1
fi

AWS_ACCOUNT=$(aws sts get-caller-identity --query Account --output text)
AWS_REGION=$(aws configure get region)
echo -e "${GREEN}✓ AWS Account: ${AWS_ACCOUNT}${NC}"
echo -e "${GREEN}✓ AWS Region: ${AWS_REGION}${NC}"

# Check Bedrock model access
echo ""
echo -e "${YELLOW}Checking Amazon Bedrock access...${NC}"
if aws bedrock list-foundation-models --region ${AWS_REGION} >/dev/null 2>&1; then
    echo -e "${GREEN}✓ Amazon Bedrock is accessible${NC}"
else
    echo -e "${YELLOW}⚠ Unable to verify Bedrock access${NC}"
    echo "Please ensure you have enabled Nova Pro model access in the Bedrock console"
fi

# Install dependencies
echo ""
echo -e "${YELLOW}Installing dependencies...${NC}"
npm install
echo -e "${GREEN}✓ Dependencies installed${NC}"

# Build TypeScript
echo ""
echo -e "${YELLOW}Building TypeScript...${NC}"
npm run build
echo -e "${GREEN}✓ Build completed${NC}"

# Synthesize CloudFormation template
echo ""
echo -e "${YELLOW}Synthesizing CloudFormation template...${NC}"
if [ "$ENVIRONMENT" = "dev" ]; then
    npm run synth:dev
elif [ "$ENVIRONMENT" = "prod" ]; then
    npm run synth:prod
else
    npm run synth -- --context environment=${ENVIRONMENT}
fi
echo -e "${GREEN}✓ Template synthesized${NC}"

# Deploy
echo ""
echo -e "${YELLOW}Deploying to AWS...${NC}"
echo -e "${YELLOW}This may take 10-15 minutes...${NC}"
echo ""

if [ "$ENVIRONMENT" = "dev" ]; then
    npm run deploy:dev
elif [ "$ENVIRONMENT" = "prod" ]; then
    npm run deploy:prod
else
    npm run deploy -- --context environment=${ENVIRONMENT}
fi

echo ""
echo -e "${GREEN}========================================${NC}"
echo -e "${GREEN}Deployment completed successfully!${NC}"
echo -e "${GREEN}========================================${NC}"
echo ""
echo -e "${YELLOW}Next steps:${NC}"
echo "1. Note the output values (API endpoint, CloudFront URL)"
echo "2. Configure frontend with API endpoint"
echo "3. Build and deploy frontend"
echo ""
echo -e "Run ${GREEN}npm run list${NC} to see deployed stacks"
echo ""
