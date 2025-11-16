# Security Configuration

This document outlines the security policies and configurations implemented in the Video Intelligent Editing Platform.

## Overview

The platform implements multiple layers of security controls to protect data, control access, and ensure secure communication between components.

## S3 Bucket Security Policies

### Video Storage Bucket

**Purpose**: Stores uploaded videos, extracted segments, and synthesized videos

**Security Controls**:
- ✅ **Public Access Blocked**: All public access is blocked using `BlockPublicAccess.BLOCK_ALL`
- ✅ **Encryption at Rest**: AES-256 server-side encryption (S3-managed keys)
- ✅ **Encryption in Transit**: SSL/TLS enforced for all requests via `enforceSSL: true`
- ✅ **CORS Configuration**: Configured for presigned URL uploads from frontend
  - Allowed Methods: GET, PUT, POST, HEAD
  - Allowed Origins: `*` (presigned URLs are time-limited and secure)
  - Allowed Headers: Content-Type, Content-Length, Content-MD5, x-amz-* headers
  - Exposed Headers: ETag, x-amz-request-id
- ✅ **Versioning**: Enabled for data protection and recovery
- ✅ **Lifecycle Policies**: Automatic cleanup after 30 days, transition to IA after 7 days

**Access Control**:
- Lambda functions access via IAM roles with least privilege
- Users upload via time-limited presigned POST URLs (15 minutes)
- Users download via time-limited signed GET URLs (1 hour)

### Frontend Hosting Bucket

**Purpose**: Hosts static frontend application files (HTML, CSS, JavaScript)

**Security Controls**:
- ✅ **Public Access Blocked**: All public access is blocked using `BlockPublicAccess.BLOCK_ALL`
- ✅ **CloudFront OAI Access**: Only CloudFront can access bucket via Origin Access Identity
- ✅ **Encryption at Rest**: AES-256 server-side encryption (S3-managed keys)
- ✅ **Encryption in Transit**: SSL/TLS enforced for all requests via `enforceSSL: true`
- ✅ **Versioning**: Enabled for rollback capability
- ✅ **Bucket Policy**: Explicit policy allowing only CloudFront OAI to read objects

**Access Control**:
- Public users access frontend only through CloudFront distribution
- CloudFront uses Origin Access Identity (OAI) to access S3
- Direct S3 access is blocked

## API Gateway Security

### Authentication & Authorization

**Current Configuration**:
- ✅ **Public API**: No authentication required (suitable for demo/MVP)
- ✅ **IAM Resource Policy**: Allows all principals to invoke API
- ⚠️ **Production Recommendation**: Implement API keys, Cognito, or IAM authentication

### CORS Configuration

**Settings**:
- ✅ **Allowed Origins**: `*` (all origins for development)
- ✅ **Allowed Methods**: GET, POST, OPTIONS
- ✅ **Allowed Headers**: Content-Type, Authorization, X-Api-Key, etc.
- ✅ **Credentials**: Disabled (allowCredentials: false)
- ✅ **Max Age**: 1 hour (3600 seconds)
- ⚠️ **Production Recommendation**: Restrict origins to CloudFront domain

### Rate Limiting & Throttling

**Settings**:
- ✅ **Burst Limit**: 100 requests
- ✅ **Rate Limit**: 50 requests per second
- ✅ **Per-Method Throttling**: Configured at API level

### Request Validation

**Settings**:
- ✅ **Body Validation**: Enabled for POST endpoints (/upload/initiate, /analyze)
- ✅ **Parameter Validation**: Enabled for GET endpoints (/status/{videoId})
- ✅ **CloudWatch Logging**: Full request/response logging enabled

### Transport Security

**Settings**:
- ✅ **HTTPS Only**: All API endpoints use HTTPS
- ✅ **TLS Version**: Minimum TLS 1.2
- ✅ **Regional Endpoint**: Uses AWS regional endpoint for better security

## Presigned URL Expiration

### Upload URLs (S3 Presigned POST)

**Configuration**:
- ✅ **Expiration Time**: 15 minutes (900 seconds)
- ✅ **Environment Variable**: `PRESIGNED_URL_EXPIRATION=900`
- ✅ **Lambda Function**: Upload Lambda
- ✅ **Purpose**: Time-limited upload access for users

**Security Benefits**:
- Limits window of opportunity for URL misuse
- Prevents long-term unauthorized access
- Automatic expiration without manual revocation

### Playback URLs (S3 Signed GET)

**Configuration**:
- ✅ **Expiration Time**: 1 hour (3600 seconds)
- ✅ **Environment Variable**: `SIGNED_URL_EXPIRATION=3600`
- ✅ **Lambda Functions**: Status Lambda, Synthesize Lambda
- ✅ **Purpose**: Time-limited playback access for synthesized videos

**Security Benefits**:
- Prevents long-term URL sharing
- Automatic expiration without manual revocation
- Balances security with user experience (enough time to watch video)

## IAM Roles & Policies

### Principle of Least Privilege

All Lambda functions use dedicated IAM roles with minimal required permissions:

**Upload Lambda Role**:
- S3: PutObject, GetObject on video bucket
- DynamoDB: PutItem, UpdateItem on VideoJobs table
- CloudWatch: Logs permissions

**Analysis Lambda Role**:
- S3: GetObject, ListBucket on video bucket
- Bedrock: InvokeModel on Nova Pro model
- DynamoDB: GetItem, PutItem, UpdateItem, Query on VideoJobs table
- Lambda: InvokeFunction on Extract Lambda

**Extract Lambda Role**:
- S3: GetObject, PutObject, ListBucket on video bucket
- MediaConvert: CreateJob, GetJob, ListJobs, DescribeEndpoints
- DynamoDB: GetItem, PutItem, UpdateItem, Query on VideoJobs table
- Lambda: InvokeFunction on Synthesize Lambda
- IAM: PassRole for MediaConvert service role

**Synthesize Lambda Role**:
- S3: GetObject, PutObject, ListBucket on video bucket
- MediaConvert: CreateJob, GetJob, ListJobs, DescribeEndpoints
- DynamoDB: GetItem, PutItem, UpdateItem, Query on VideoJobs table
- IAM: PassRole for MediaConvert service role

**Status Lambda Role**:
- S3: GetObject on video bucket (for signed URLs)
- DynamoDB: GetItem, Query on VideoJobs table
- CloudWatch: Logs permissions

## CloudFront Security

### Distribution Configuration

**Settings**:
- ✅ **HTTPS Only**: Redirects HTTP to HTTPS
- ✅ **TLS Version**: Minimum TLS 1.2 (2021 security policy)
- ✅ **HTTP/2 & HTTP/3**: Enabled for better performance and security
- ✅ **Origin Access Identity**: Restricts S3 access to CloudFront only
- ✅ **Compression**: Gzip and Brotli enabled

### Caching & Security Headers

**Settings**:
- ✅ **Cache Policies**: Separate policies for HTML (no cache) and static assets (7 days)
- ✅ **Error Handling**: Custom error pages for 403/404 (SPA routing)
- ⚠️ **Security Headers**: Consider adding via Lambda@Edge:
  - Content-Security-Policy
  - X-Content-Type-Options
  - X-Frame-Options
  - Strict-Transport-Security

## DynamoDB Security

### Table Configuration

**Settings**:
- ✅ **Encryption at Rest**: AWS-managed keys
- ✅ **Point-in-Time Recovery**: Enabled for production
- ✅ **TTL**: Automatic cleanup of old records (30 days)
- ✅ **IAM Access Control**: Lambda functions access via IAM roles

## Network Security

### VPC Configuration

**Current Setup**:
- ⚠️ **No VPC**: Lambda functions run in AWS-managed VPC
- ⚠️ **Production Recommendation**: Consider VPC for Lambda functions with:
  - Private subnets for Lambda functions
  - VPC endpoints for AWS services (S3, DynamoDB, Bedrock)
  - NAT Gateway for internet access
  - Security groups for network-level access control

## Monitoring & Logging

### CloudWatch Logs

**Configuration**:
- ✅ **Lambda Logs**: All Lambda functions log to CloudWatch
- ✅ **API Gateway Logs**: Full request/response logging
- ✅ **Log Retention**: 1 week for development, longer for production
- ✅ **Structured Logging**: JSON format for easy parsing

### CloudWatch Metrics

**Configuration**:
- ✅ **API Gateway Metrics**: Request count, latency, errors
- ✅ **Lambda Metrics**: Invocations, duration, errors, throttles
- ✅ **Custom Metrics**: Consider adding for business logic

## Security Best Practices

### Implemented ✅

1. **Encryption**: All data encrypted at rest and in transit
2. **Least Privilege**: IAM roles with minimal required permissions
3. **Time-Limited Access**: Presigned URLs with appropriate expiration
4. **Public Access Blocked**: S3 buckets block all public access
5. **HTTPS Enforcement**: All endpoints use HTTPS/TLS
6. **Request Validation**: API Gateway validates requests
7. **Rate Limiting**: API Gateway throttling configured
8. **Logging**: Comprehensive logging for audit trail
9. **Versioning**: S3 versioning for data recovery
10. **Lifecycle Policies**: Automatic cleanup of old data

### Recommended for Production ⚠️

1. **Authentication**: Implement Cognito or API keys for API access
2. **CORS Restriction**: Limit allowed origins to CloudFront domain
3. **WAF**: Add AWS WAF for additional API protection
4. **Security Headers**: Add security headers via Lambda@Edge
5. **VPC**: Move Lambda functions to VPC with private subnets
6. **Secrets Management**: Use AWS Secrets Manager for sensitive data
7. **CloudTrail**: Enable CloudTrail for API audit logging
8. **GuardDuty**: Enable GuardDuty for threat detection
9. **Config**: Use AWS Config for compliance monitoring
10. **Penetration Testing**: Regular security assessments

## Compliance Considerations

### Data Protection

- ✅ **Data at Rest**: Encrypted with AES-256
- ✅ **Data in Transit**: TLS 1.2+ for all communications
- ✅ **Data Retention**: Automatic deletion after 30 days
- ✅ **Data Recovery**: Versioning and point-in-time recovery

### Access Control

- ✅ **Authentication**: IAM-based for AWS services
- ✅ **Authorization**: Role-based access control (RBAC)
- ✅ **Audit Logging**: CloudWatch logs for all operations

### Privacy

- ⚠️ **User Data**: No PII collected in current implementation
- ⚠️ **Video Content**: User-uploaded videos stored temporarily
- ⚠️ **Data Residency**: Consider regional restrictions for production

## Security Incident Response

### Monitoring

1. **CloudWatch Alarms**: Set up alarms for unusual activity
2. **Log Analysis**: Regular review of CloudWatch logs
3. **Metrics Monitoring**: Track API errors and Lambda failures

### Response Plan

1. **Identify**: Detect security incidents via monitoring
2. **Contain**: Disable compromised resources (API keys, IAM roles)
3. **Investigate**: Analyze CloudWatch logs and CloudTrail events
4. **Remediate**: Apply fixes and update security policies
5. **Review**: Post-incident review and documentation

## Security Updates

### Regular Maintenance

- ✅ **Lambda Runtime**: Python 3.12 (keep updated)
- ✅ **Dependencies**: Regular updates via requirements.txt
- ✅ **CDK Version**: Keep CDK libraries updated
- ✅ **Security Patches**: Apply AWS service updates automatically

### Version Control

- ✅ **Infrastructure as Code**: All resources defined in CDK
- ✅ **Git Repository**: Version control for all code
- ✅ **Change Management**: Review and approve all changes

## Contact & Support

For security concerns or questions:
- Review AWS Security Best Practices documentation
- Contact AWS Support for security guidance
- Follow AWS Security Bulletins for updates

---

**Last Updated**: 2025-01-15  
**Version**: 1.0  
**Status**: Development/MVP Configuration
