#!/bin/bash

# Video Intelligent Editing Platform - Bootstrap Script
# This script bootstraps the AWS account for CDK deployments

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo -e "${GREEN}========================================${NC}"
echo -e "${GREEN}CDK Bootstrap Script${NC}"
echo -e "${GREEN}========================================${NC}"
echo ""

# Check AWS credentials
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
echo ""

# Confirm bootstrap
echo -e "${YELLOW}This will bootstrap CDK in your AWS account.${NC}"
echo -e "Account: ${AWS_ACCOUNT}"
echo -e "Region: ${AWS_REGION}"
echo ""
read -p "Continue? (y/n) " -n 1 -r
echo ""

if [[ ! $REPLY =~ ^[Yy]$ ]]; then
    echo "Bootstrap cancelled"
    exit 0
fi

# Bootstrap CDK
echo ""
echo -e "${YELLOW}Bootstrapping CDK...${NC}"
cdk bootstrap aws://${AWS_ACCOUNT}/${AWS_REGION}

echo ""
echo -e "${GREEN}========================================${NC}"
echo -e "${GREEN}Bootstrap completed successfully!${NC}"
echo -e "${GREEN}========================================${NC}"
echo ""
echo -e "${YELLOW}Next steps:${NC}"
echo "1. Run deployment script: ./scripts/deploy.sh dev"
echo ""
