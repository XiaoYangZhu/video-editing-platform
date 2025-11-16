#!/usr/bin/env node
import * as cdk from 'aws-cdk-lib';
import { VideoEditingPlatformStack } from '../lib/video-editing-platform-stack';

const app = new cdk.App();

// Get configuration from context
const projectName = app.node.tryGetContext('projectName') || 'video-editing-platform';
const environment = app.node.tryGetContext('environment') || 'dev';

new VideoEditingPlatformStack(app, `${projectName}-${environment}`, {
  env: {
    account: process.env.CDK_DEFAULT_ACCOUNT,
    region: process.env.CDK_DEFAULT_REGION,
  },
  description: 'Video Intelligent Editing Platform - Serverless video editing with AI-powered analysis',
  tags: {
    Project: projectName,
    Environment: environment,
    ManagedBy: 'CDK',
  },
});
