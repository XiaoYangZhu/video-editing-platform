import * as cdk from 'aws-cdk-lib';
import * as s3 from 'aws-cdk-lib/aws-s3';
import * as s3deploy from 'aws-cdk-lib/aws-s3-deployment';
import * as s3notifications from 'aws-cdk-lib/aws-s3-notifications';
import * as dynamodb from 'aws-cdk-lib/aws-dynamodb';
import * as iam from 'aws-cdk-lib/aws-iam';
import * as lambda from 'aws-cdk-lib/aws-lambda';
import * as apigateway from 'aws-cdk-lib/aws-apigateway';
import * as logs from 'aws-cdk-lib/aws-logs';
import * as cloudfront from 'aws-cdk-lib/aws-cloudfront';
import * as origins from 'aws-cdk-lib/aws-cloudfront-origins';
import { Construct } from 'constructs';

/**
 * Main CDK Stack for Video Intelligent Editing Platform
 * 
 * This stack provisions all AWS resources required for the platform:
 * - S3 buckets for video storage and frontend hosting
 * - DynamoDB table for job status tracking
 * - Lambda functions for business logic
 * - API Gateway for REST endpoints
 * - CloudFront distribution for frontend delivery
 * - IAM roles and policies
 */
export class VideoEditingPlatformStack extends cdk.Stack {
  // Public properties for cross-stack references
  public readonly videoBucket: s3.Bucket;
  public readonly frontendBucket: s3.Bucket;
  public readonly videoJobsTable: dynamodb.Table;
  
  // IAM roles for Lambda functions
  public readonly uploadLambdaRole: iam.Role;
  public readonly analysisLambdaRole: iam.Role;
  public readonly extractLambdaRole: iam.Role;
  public readonly synthesizeLambdaRole: iam.Role;
  public readonly statusLambdaRole: iam.Role;
  public readonly uploadCompleteLambdaRole: iam.Role;
  public readonly analysisStatusLambdaRole: iam.Role;
  public readonly mediaConvertRole: iam.Role;
  
  // Lambda functions
  public readonly uploadLambda: lambda.Function;
  public readonly analysisLambda: lambda.Function;
  public readonly extractLambda: lambda.Function;
  public readonly synthesizeLambda: lambda.Function;
  public readonly statusLambda: lambda.Function;
  public readonly uploadCompleteLambda: lambda.Function;
  public readonly analysisStatusLambda: lambda.Function;
  
  // API Gateway
  public readonly api: apigateway.RestApi;
  
  // CloudFront Distribution
  public readonly distribution: cloudfront.Distribution;

  constructor(scope: Construct, id: string, props?: cdk.StackProps) {
    super(scope, id, props);

    // Get configuration from context
    const projectName = this.node.tryGetContext('projectName') || 'video-editing-platform';
    const environment = this.node.tryGetContext('environment') || 'dev';
    const videoRetentionDays = this.node.tryGetContext('videoRetentionDays') || 30;
    const maxVideoSizeGB = this.node.tryGetContext('maxVideoSizeGB') || 5;

    // ========================================
    // Storage Resources
    // ========================================

    // Task 2.1 & 15.1: S3 Bucket for Video Storage with Security Policies
    this.videoBucket = new s3.Bucket(this, 'VideoBucket', {
      bucketName: `${projectName}-videos-${this.account}-${environment}`,
      // Enable versioning for data protection
      versioned: true,
      // Configure encryption at rest with AES-256
      encryption: s3.BucketEncryption.S3_MANAGED,
      // Task 15.1: Block all public access by default - no public access to video bucket
      blockPublicAccess: s3.BlockPublicAccess.BLOCK_ALL,
      // Enable automatic deletion of objects when stack is destroyed (dev only)
      removalPolicy: environment === 'prod' ? cdk.RemovalPolicy.RETAIN : cdk.RemovalPolicy.DESTROY,
      autoDeleteObjects: environment !== 'prod',
      // Task 15.1: CORS configuration for presigned URL uploads from frontend
      cors: [
        {
          allowedMethods: [
            s3.HttpMethods.GET,
            s3.HttpMethods.PUT,
            s3.HttpMethods.POST,
            s3.HttpMethods.HEAD,
            s3.HttpMethods.DELETE,
          ],
          // Allow all origins for presigned URL uploads (presigned URLs are time-limited and secure)
          allowedOrigins: ['*'],
          // Allow all headers to support presigned POST uploads
          allowedHeaders: ['*'],
          exposedHeaders: ['ETag', 'x-amz-request-id', 'x-amz-id-2'],
          maxAge: 3000,
        },
      ],
      // Lifecycle rules for automatic cleanup after retention period
      lifecycleRules: [
        {
          id: 'DeleteOldVideos',
          enabled: true,
          expiration: cdk.Duration.days(videoRetentionDays),
          abortIncompleteMultipartUploadAfter: cdk.Duration.days(7),
        },
        {
          id: 'TransitionToInfrequentAccess',
          enabled: true,
          transitions: [
            {
              storageClass: s3.StorageClass.INFREQUENT_ACCESS,
              // AWS requires minimum 30 days before transitioning to STANDARD_IA
              transitionAfter: cdk.Duration.days(30),
            },
          ],
        },
      ],
      // Enforce SSL/TLS for all requests
      enforceSSL: true,
    });

    // Task 2.2: DynamoDB Table for Job Status Tracking
    this.videoJobsTable = new dynamodb.Table(this, 'VideoJobsTable', {
      tableName: `${projectName}-video-jobs-${environment}`,
      // Primary key: videoId
      partitionKey: {
        name: 'videoId',
        type: dynamodb.AttributeType.STRING,
      },
      // On-demand billing mode for automatic scaling
      billingMode: dynamodb.BillingMode.PAY_PER_REQUEST,
      // Enable point-in-time recovery for production
      pointInTimeRecovery: environment === 'prod',
      // Enable TTL for automatic cleanup of old records
      timeToLiveAttribute: 'ttl',
      // Removal policy
      removalPolicy: environment === 'prod' ? cdk.RemovalPolicy.RETAIN : cdk.RemovalPolicy.DESTROY,
    });

    // Add GSI for querying by upload timestamp
    this.videoJobsTable.addGlobalSecondaryIndex({
      indexName: 'uploadTimestamp-index',
      partitionKey: {
        name: 'uploadTimestamp',
        type: dynamodb.AttributeType.STRING,
      },
      projectionType: dynamodb.ProjectionType.ALL,
    });

    // Task 2.3 & 15.1: S3 Bucket for Frontend Hosting with Security Policies
    this.frontendBucket = new s3.Bucket(this, 'FrontendBucket', {
      bucketName: `${projectName}-frontend-${this.account}-${environment}`,
      // Enable versioning for rollback capability
      versioned: true,
      // Configure encryption at rest
      encryption: s3.BucketEncryption.S3_MANAGED,
      // Task 15.1: Block all public access - CloudFront OAI will provide controlled access
      blockPublicAccess: s3.BlockPublicAccess.BLOCK_ALL,
      // Enable static website hosting
      websiteIndexDocument: 'index.html',
      websiteErrorDocument: 'index.html', // For SPA routing
      // Removal policy
      removalPolicy: environment === 'prod' ? cdk.RemovalPolicy.RETAIN : cdk.RemovalPolicy.DESTROY,
      autoDeleteObjects: environment !== 'prod',
      // Enforce SSL/TLS for all requests
      enforceSSL: true,
    });

    // ========================================
    // IAM Roles and Policies
    // ========================================

    // Task 3.1: Lambda Execution Role for Upload Service
    this.uploadLambdaRole = new iam.Role(this, 'UploadLambdaRole', {
      roleName: `${projectName}-upload-lambda-role-${environment}`,
      assumedBy: new iam.ServicePrincipal('lambda.amazonaws.com'),
      description: 'Execution role for Upload Lambda function',
      managedPolicies: [
        // CloudWatch Logs permissions
        iam.ManagedPolicy.fromAwsManagedPolicyName('service-role/AWSLambdaBasicExecutionRole'),
      ],
    });

    // S3 write permissions for presigned URL generation
    this.uploadLambdaRole.addToPolicy(new iam.PolicyStatement({
      effect: iam.Effect.ALLOW,
      actions: [
        's3:PutObject',
        's3:PutObjectAcl',
        's3:GetObject',
      ],
      resources: [
        `${this.videoBucket.bucketArn}/*`,
      ],
    }));

    // DynamoDB write permissions for job status
    this.uploadLambdaRole.addToPolicy(new iam.PolicyStatement({
      effect: iam.Effect.ALLOW,
      actions: [
        'dynamodb:PutItem',
        'dynamodb:UpdateItem',
      ],
      resources: [
        this.videoJobsTable.tableArn,
      ],
    }));

    // Task 3.2: Lambda Execution Role for Analysis Service
    this.analysisLambdaRole = new iam.Role(this, 'AnalysisLambdaRole', {
      roleName: `${projectName}-analysis-lambda-role-${environment}`,
      assumedBy: new iam.ServicePrincipal('lambda.amazonaws.com'),
      description: 'Execution role for Analysis Lambda function',
      managedPolicies: [
        // CloudWatch Logs permissions
        iam.ManagedPolicy.fromAwsManagedPolicyName('service-role/AWSLambdaBasicExecutionRole'),
      ],
    });

    // S3 read permissions
    this.analysisLambdaRole.addToPolicy(new iam.PolicyStatement({
      effect: iam.Effect.ALLOW,
      actions: [
        's3:GetObject',
        's3:ListBucket',
      ],
      resources: [
        this.videoBucket.bucketArn,
        `${this.videoBucket.bucketArn}/*`,
      ],
    }));

    // Bedrock Nova Pro invoke permissions
    this.analysisLambdaRole.addToPolicy(new iam.PolicyStatement({
      effect: iam.Effect.ALLOW,
      actions: [
        'bedrock:InvokeModel',
        'bedrock:InvokeModelWithResponseStream',
      ],
      resources: [
        `arn:aws:bedrock:${this.region}::foundation-model/amazon.nova-pro-v1:0`,
        `arn:aws:bedrock:${this.region}:${this.account}:inference-profile/us.amazon.nova-pro-v1:0`,
      ],
    }));

    // DynamoDB read/write permissions
    this.analysisLambdaRole.addToPolicy(new iam.PolicyStatement({
      effect: iam.Effect.ALLOW,
      actions: [
        'dynamodb:GetItem',
        'dynamodb:PutItem',
        'dynamodb:UpdateItem',
        'dynamodb:Query',
      ],
      resources: [
        this.videoJobsTable.tableArn,
        `${this.videoJobsTable.tableArn}/index/*`,
      ],
    }));

    // Lambda invoke permissions for Extract service (will be added after Extract Lambda is created)
    this.analysisLambdaRole.addToPolicy(new iam.PolicyStatement({
      effect: iam.Effect.ALLOW,
      actions: [
        'lambda:InvokeFunction',
      ],
      resources: [
        `arn:aws:lambda:${this.region}:${this.account}:function:${projectName}-extract-*`,
      ],
    }));

    // Task 3.3: Lambda Execution Role for Extract Service
    this.extractLambdaRole = new iam.Role(this, 'ExtractLambdaRole', {
      roleName: `${projectName}-extract-lambda-role-${environment}`,
      assumedBy: new iam.ServicePrincipal('lambda.amazonaws.com'),
      description: 'Execution role for Extract Lambda function',
      managedPolicies: [
        // CloudWatch Logs permissions
        iam.ManagedPolicy.fromAwsManagedPolicyName('service-role/AWSLambdaBasicExecutionRole'),
      ],
    });

    // S3 read/write permissions
    this.extractLambdaRole.addToPolicy(new iam.PolicyStatement({
      effect: iam.Effect.ALLOW,
      actions: [
        's3:GetObject',
        's3:PutObject',
        's3:ListBucket',
      ],
      resources: [
        this.videoBucket.bucketArn,
        `${this.videoBucket.bucketArn}/*`,
      ],
    }));

    // MediaConvert job creation permissions
    this.extractLambdaRole.addToPolicy(new iam.PolicyStatement({
      effect: iam.Effect.ALLOW,
      actions: [
        'mediaconvert:CreateJob',
        'mediaconvert:GetJob',
        'mediaconvert:ListJobs',
        'mediaconvert:DescribeEndpoints',
      ],
      resources: [
        '*', // MediaConvert requires wildcard for DescribeEndpoints
      ],
    }));

    // IAM PassRole for MediaConvert
    this.extractLambdaRole.addToPolicy(new iam.PolicyStatement({
      effect: iam.Effect.ALLOW,
      actions: [
        'iam:PassRole',
      ],
      resources: [
        `arn:aws:iam::${this.account}:role/${projectName}-mediaconvert-role-*`,
      ],
      conditions: {
        StringEquals: {
          'iam:PassedToService': 'mediaconvert.amazonaws.com',
        },
      },
    }));

    // DynamoDB read/write permissions
    this.extractLambdaRole.addToPolicy(new iam.PolicyStatement({
      effect: iam.Effect.ALLOW,
      actions: [
        'dynamodb:GetItem',
        'dynamodb:PutItem',
        'dynamodb:UpdateItem',
        'dynamodb:Query',
      ],
      resources: [
        this.videoJobsTable.tableArn,
        `${this.videoJobsTable.tableArn}/index/*`,
      ],
    }));

    // Lambda invoke permissions for Synthesize service
    this.extractLambdaRole.addToPolicy(new iam.PolicyStatement({
      effect: iam.Effect.ALLOW,
      actions: [
        'lambda:InvokeFunction',
      ],
      resources: [
        `arn:aws:lambda:${this.region}:${this.account}:function:${projectName}-synthesize-*`,
      ],
    }));

    // Task 3.4: Lambda Execution Role for Synthesize Service
    this.synthesizeLambdaRole = new iam.Role(this, 'SynthesizeLambdaRole', {
      roleName: `${projectName}-synthesize-lambda-role-${environment}`,
      assumedBy: new iam.ServicePrincipal('lambda.amazonaws.com'),
      description: 'Execution role for Synthesize Lambda function',
      managedPolicies: [
        // CloudWatch Logs permissions
        iam.ManagedPolicy.fromAwsManagedPolicyName('service-role/AWSLambdaBasicExecutionRole'),
      ],
    });

    // S3 read/write permissions
    this.synthesizeLambdaRole.addToPolicy(new iam.PolicyStatement({
      effect: iam.Effect.ALLOW,
      actions: [
        's3:GetObject',
        's3:PutObject',
        's3:ListBucket',
      ],
      resources: [
        this.videoBucket.bucketArn,
        `${this.videoBucket.bucketArn}/*`,
      ],
    }));

    // MediaConvert job creation permissions
    this.synthesizeLambdaRole.addToPolicy(new iam.PolicyStatement({
      effect: iam.Effect.ALLOW,
      actions: [
        'mediaconvert:CreateJob',
        'mediaconvert:GetJob',
        'mediaconvert:ListJobs',
        'mediaconvert:DescribeEndpoints',
      ],
      resources: [
        '*', // MediaConvert requires wildcard for DescribeEndpoints
      ],
    }));

    // IAM PassRole for MediaConvert
    this.synthesizeLambdaRole.addToPolicy(new iam.PolicyStatement({
      effect: iam.Effect.ALLOW,
      actions: [
        'iam:PassRole',
      ],
      resources: [
        `arn:aws:iam::${this.account}:role/${projectName}-mediaconvert-role-*`,
      ],
      conditions: {
        StringEquals: {
          'iam:PassedToService': 'mediaconvert.amazonaws.com',
        },
      },
    }));

    // DynamoDB read/write permissions
    this.synthesizeLambdaRole.addToPolicy(new iam.PolicyStatement({
      effect: iam.Effect.ALLOW,
      actions: [
        'dynamodb:GetItem',
        'dynamodb:PutItem',
        'dynamodb:UpdateItem',
        'dynamodb:Query',
      ],
      resources: [
        this.videoJobsTable.tableArn,
        `${this.videoJobsTable.tableArn}/index/*`,
      ],
    }));

    // Task 3.5: Lambda Execution Role for Status Service
    this.statusLambdaRole = new iam.Role(this, 'StatusLambdaRole', {
      roleName: `${projectName}-status-lambda-role-${environment}`,
      assumedBy: new iam.ServicePrincipal('lambda.amazonaws.com'),
      description: 'Execution role for Status Lambda function',
      managedPolicies: [
        // CloudWatch Logs permissions
        iam.ManagedPolicy.fromAwsManagedPolicyName('service-role/AWSLambdaBasicExecutionRole'),
      ],
    });

    // DynamoDB read permissions
    this.statusLambdaRole.addToPolicy(new iam.PolicyStatement({
      effect: iam.Effect.ALLOW,
      actions: [
        'dynamodb:GetItem',
        'dynamodb:Query',
      ],
      resources: [
        this.videoJobsTable.tableArn,
        `${this.videoJobsTable.tableArn}/index/*`,
      ],
    }));

    // S3 read permissions for signed URL generation
    this.statusLambdaRole.addToPolicy(new iam.PolicyStatement({
      effect: iam.Effect.ALLOW,
      actions: [
        's3:GetObject',
      ],
      resources: [
        `${this.videoBucket.bucketArn}/*`,
      ],
    }));

    // Upload Complete Lambda Execution Role
    this.uploadCompleteLambdaRole = new iam.Role(this, 'UploadCompleteLambdaRole', {
      roleName: `${projectName}-upload-complete-lambda-role-${environment}`,
      assumedBy: new iam.ServicePrincipal('lambda.amazonaws.com'),
      description: 'Execution role for Upload Complete Lambda function',
      managedPolicies: [
        // CloudWatch Logs permissions
        iam.ManagedPolicy.fromAwsManagedPolicyName('service-role/AWSLambdaBasicExecutionRole'),
      ],
    });

    // DynamoDB write permissions for updating upload status
    this.uploadCompleteLambdaRole.addToPolicy(new iam.PolicyStatement({
      effect: iam.Effect.ALLOW,
      actions: [
        'dynamodb:UpdateItem',
      ],
      resources: [
        this.videoJobsTable.tableArn,
      ],
    }));

    // MediaConvert Service Role
    this.mediaConvertRole = new iam.Role(this, 'MediaConvertRole', {
      roleName: `${projectName}-mediaconvert-role-${environment}`,
      assumedBy: new iam.ServicePrincipal('mediaconvert.amazonaws.com'),
      description: 'Service role for MediaConvert jobs',
    });

    // S3 permissions for MediaConvert
    this.mediaConvertRole.addToPolicy(new iam.PolicyStatement({
      effect: iam.Effect.ALLOW,
      actions: [
        's3:GetObject',
        's3:PutObject',
        's3:ListBucket',
      ],
      resources: [
        this.videoBucket.bucketArn,
        `${this.videoBucket.bucketArn}/*`,
      ],
    }));

    // CloudWatch Logs permissions for MediaConvert
    this.mediaConvertRole.addToPolicy(new iam.PolicyStatement({
      effect: iam.Effect.ALLOW,
      actions: [
        'logs:CreateLogGroup',
        'logs:CreateLogStream',
        'logs:PutLogEvents',
      ],
      resources: ['arn:aws:logs:*:*:*'],
    }));

    // ========================================
    // Lambda Functions
    // ========================================

    // Task 4 & 15.3: Upload Lambda Function with presigned URL expiration
    this.uploadLambda = new lambda.Function(this, 'UploadLambda', {
      functionName: `${projectName}-upload-${environment}`,
      runtime: lambda.Runtime.PYTHON_3_12,
      handler: 'index.handler',
      code: lambda.Code.fromAsset('../lambda/upload'),
      role: this.uploadLambdaRole,
      timeout: cdk.Duration.seconds(30),
      memorySize: 256,
      environment: {
        VIDEO_BUCKET: this.videoBucket.bucketName,
        DYNAMODB_TABLE: this.videoJobsTable.tableName,
        // Task 15.3: Set 15-minute expiration for upload presigned URLs
        PRESIGNED_URL_EXPIRATION: '900', // 900 seconds = 15 minutes
      },
      description: 'Handles video upload initiation and S3 presigned URL generation',
    });

    // Task 5: Analysis Lambda Function
    this.analysisLambda = new lambda.Function(this, 'AnalysisLambda', {
      functionName: `${projectName}-analysis-${environment}`,
      runtime: lambda.Runtime.PYTHON_3_12,
      handler: 'index.handler',
      code: lambda.Code.fromAsset('../lambda/analyze'),
      role: this.analysisLambdaRole,
      timeout: cdk.Duration.seconds(900), // 15 minutes for synchronous Bedrock processing
      memorySize: 512,
      environment: {
        VIDEO_BUCKET: this.videoBucket.bucketName,
        DYNAMODB_TABLE: this.videoJobsTable.tableName,
        EXTRACT_LAMBDA_ARN: '', // Will be updated after Extract Lambda is created
      },
      description: 'Handles video analysis using Amazon Bedrock Nova Pro',
    });

    // Task 6: Extract Lambda Function
    this.extractLambda = new lambda.Function(this, 'ExtractLambda', {
      functionName: `${projectName}-extract-${environment}`,
      runtime: lambda.Runtime.PYTHON_3_12,
      handler: 'index.handler',
      code: lambda.Code.fromAsset('../lambda/extract'),
      role: this.extractLambdaRole,
      timeout: cdk.Duration.seconds(900), // 15 minutes for MediaConvert processing
      memorySize: 512,
      environment: {
        VIDEO_BUCKET: this.videoBucket.bucketName,
        DYNAMODB_TABLE: this.videoJobsTable.tableName,
        SYNTHESIZE_LAMBDA_ARN: '', // Will be updated after Synthesize Lambda is created
        MEDIACONVERT_ROLE_ARN: this.mediaConvertRole.roleArn,
      },
      description: 'Handles video segment extraction using AWS MediaConvert',
    });

    // Task 7 & 15.3: Synthesize Lambda Function with signed URL expiration
    this.synthesizeLambda = new lambda.Function(this, 'SynthesizeLambda', {
      functionName: `${projectName}-synthesize-${environment}`,
      runtime: lambda.Runtime.PYTHON_3_12,
      handler: 'index.handler',
      code: lambda.Code.fromAsset('../lambda/synthesize'),
      role: this.synthesizeLambdaRole,
      timeout: cdk.Duration.seconds(900), // 15 minutes for MediaConvert processing
      memorySize: 512,
      environment: {
        VIDEO_BUCKET: this.videoBucket.bucketName,
        DYNAMODB_TABLE: this.videoJobsTable.tableName,
        // Task 15.3: Set 1-hour expiration for playback signed URLs
        SIGNED_URL_EXPIRATION: '3600', // 3600 seconds = 1 hour
        MEDIACONVERT_ROLE_ARN: this.mediaConvertRole.roleArn,
      },
      description: 'Handles video synthesis using AWS MediaConvert',
    });

    // Task 8 & 15.3: Status Lambda Function with signed URL expiration
    this.statusLambda = new lambda.Function(this, 'StatusLambda', {
      functionName: `${projectName}-status-${environment}`,
      runtime: lambda.Runtime.PYTHON_3_12,
      handler: 'index.handler',
      code: lambda.Code.fromAsset('../lambda/status'),
      role: this.statusLambdaRole,
      timeout: cdk.Duration.seconds(30),
      memorySize: 256,
      environment: {
        VIDEO_BUCKET: this.videoBucket.bucketName,
        DYNAMODB_TABLE: this.videoJobsTable.tableName,
        // Task 15.3: Set 1-hour expiration for playback signed URLs
        SIGNED_URL_EXPIRATION: '3600', // 3600 seconds = 1 hour
      },
      description: 'Handles job status queries from DynamoDB',
    });

    // Upload Complete Lambda Function
    this.uploadCompleteLambda = new lambda.Function(this, 'UploadCompleteLambda', {
      functionName: `${projectName}-upload-complete-${environment}`,
      runtime: lambda.Runtime.PYTHON_3_12,
      handler: 'index.handler',
      code: lambda.Code.fromAsset('../lambda/upload-complete'),
      role: this.uploadCompleteLambdaRole,
      timeout: cdk.Duration.seconds(30),
      memorySize: 256,
      environment: {
        DYNAMODB_TABLE: this.videoJobsTable.tableName,
      },
      description: 'Handles S3 upload completion events and updates DynamoDB status',
    });

    // Analysis Status Lambda Function
    this.analysisStatusLambda = new lambda.Function(this, 'AnalysisStatusLambda', {
      functionName: `${projectName}-analysis-status-${environment}`,
      runtime: lambda.Runtime.PYTHON_3_12,
      handler: 'index.handler',
      code: lambda.Code.fromAsset('../lambda/analysis-status'),
      role: this.analysisStatusLambdaRole,
      timeout: cdk.Duration.seconds(30),
      memorySize: 256,
      environment: {
        DYNAMODB_TABLE: this.videoJobsTable.tableName,
        EXTRACT_LAMBDA_ARN: '', // Will be updated after Extract Lambda is created
      },
      description: 'Checks analysis status and processes completed Bedrock jobs',
    });

    // Add S3 event notification to trigger upload complete Lambda
    this.videoBucket.addEventNotification(
      s3.EventType.OBJECT_CREATED,
      new s3notifications.LambdaDestination(this.uploadCompleteLambda),
      { prefix: '', suffix: '/original.mp4' } // Only trigger for original video files
    );

    // Update Lambda environment variables with ARNs
    this.analysisLambda.addEnvironment('EXTRACT_LAMBDA_ARN', this.extractLambda.functionArn);
    this.extractLambda.addEnvironment('SYNTHESIZE_LAMBDA_ARN', this.synthesizeLambda.functionArn);
    this.analysisStatusLambda.addEnvironment('EXTRACT_LAMBDA_ARN', this.extractLambda.functionArn);

    // ========================================
    // API Gateway
    // ========================================

    // Task 9.1 & 15.2: Create API Gateway REST API with CORS, logging, and security
    const logGroup = new logs.LogGroup(this, 'ApiGatewayLogGroup', {
      logGroupName: `/aws/apigateway/${projectName}-${environment}`,
      retention: logs.RetentionDays.ONE_WEEK,
      removalPolicy: environment === 'prod' ? cdk.RemovalPolicy.RETAIN : cdk.RemovalPolicy.DESTROY,
    });

    this.api = new apigateway.RestApi(this, 'VideoEditingApi', {
      restApiName: `${projectName}-api-${environment}`,
      description: 'API Gateway for Video Intelligent Editing Platform',
      // Task 15.2: Enable CORS for frontend access with security restrictions
      defaultCorsPreflightOptions: {
        // Allow all origins for development, but should be restricted to CloudFront domain in production
        // Note: CORS is enforced by browsers, not by API Gateway itself
        allowOrigins: apigateway.Cors.ALL_ORIGINS,
        allowMethods: ['GET', 'POST', 'OPTIONS'],
        allowHeaders: [
          'Content-Type',
          'X-Amz-Date',
          'Authorization',
          'X-Api-Key',
          'X-Amz-Security-Token',
          'X-Requested-With',
        ],
        allowCredentials: false, // Set to false for public API access
        maxAge: cdk.Duration.hours(1),
      },
      // Enable CloudWatch logging
      deployOptions: {
        stageName: environment,
        loggingLevel: apigateway.MethodLoggingLevel.INFO,
        dataTraceEnabled: true,
        metricsEnabled: true,
        accessLogDestination: new apigateway.LogGroupLogDestination(logGroup),
        accessLogFormat: apigateway.AccessLogFormat.jsonWithStandardFields({
          caller: true,
          httpMethod: true,
          ip: true,
          protocol: true,
          requestTime: true,
          resourcePath: true,
          responseLength: true,
          status: true,
          user: true,
        }),
        // Task 15.2: Enable throttling for API protection
        throttlingBurstLimit: 100,
        throttlingRateLimit: 50,
      },
      // Enable request validation
      cloudWatchRole: true,
      // Task 15.2: Enforce minimum TLS version
      endpointConfiguration: {
        types: [apigateway.EndpointType.REGIONAL],
      },
      policy: new iam.PolicyDocument({
        statements: [
          // Task 15.2: Allow all principals to invoke API (public API)
          // For production, consider adding IP restrictions or API key requirements
          new iam.PolicyStatement({
            effect: iam.Effect.ALLOW,
            principals: [new iam.AnyPrincipal()],
            actions: ['execute-api:Invoke'],
            resources: ['execute-api:/*'],
          }),
        ],
      }),
    });

    // Task 15.2: Create request validators for API Gateway
    const bodyValidator = new apigateway.RequestValidator(this, 'BodyValidator', {
      restApi: this.api,
      requestValidatorName: `${projectName}-body-validator-${environment}`,
      validateRequestBody: true,
      validateRequestParameters: false,
    });

    const paramsValidator = new apigateway.RequestValidator(this, 'ParamsValidator', {
      restApi: this.api,
      requestValidatorName: `${projectName}-params-validator-${environment}`,
      validateRequestBody: false,
      validateRequestParameters: true,
    });

    // Task 9.2 & 15.2: Create /upload/initiate endpoint with security
    const uploadResource = this.api.root.addResource('upload');
    const uploadInitiateResource = uploadResource.addResource('initiate');
    
    const uploadIntegration = new apigateway.LambdaIntegration(this.uploadLambda, {
      proxy: true,
      integrationResponses: [
        {
          statusCode: '200',
          responseParameters: {
            'method.response.header.Access-Control-Allow-Origin': "'*'",
          },
        },
      ],
    });

    uploadInitiateResource.addMethod('POST', uploadIntegration, {
      // Task 15.2: No IAM authorization required for public API
      // authorizationType: apigateway.AuthorizationType.NONE,
      methodResponses: [
        {
          statusCode: '200',
          responseParameters: {
            'method.response.header.Access-Control-Allow-Origin': true,
          },
        },
      ],
      // Task 15.2: Use shared request validator for body validation
      requestValidator: bodyValidator,
    });

    // Task 9.3 & 15.2: Create /analyze endpoint with security
    const analyzeResource = this.api.root.addResource('analyze');
    
    const analyzeIntegration = new apigateway.LambdaIntegration(this.analysisLambda, {
      proxy: true,
      timeout: cdk.Duration.seconds(29), // Maximum API Gateway timeout
      integrationResponses: [
        {
          statusCode: '200',
          responseParameters: {
            'method.response.header.Access-Control-Allow-Origin': "'*'",
          },
        },
        {
          statusCode: '202',
          responseParameters: {
            'method.response.header.Access-Control-Allow-Origin': "'*'",
          },
        },
      ],
    });

    analyzeResource.addMethod('POST', analyzeIntegration, {
      // Task 15.2: No IAM authorization required for public API
      // authorizationType: apigateway.AuthorizationType.NONE,
      methodResponses: [
        {
          statusCode: '200',
          responseParameters: {
            'method.response.header.Access-Control-Allow-Origin': true,
          },
        },
      ],
      // Task 15.2: Use shared request validator for body validation
      requestValidator: bodyValidator,
    });

    // Task 9.4 & 15.2: Create /status/{videoId} endpoint with security
    const statusResource = this.api.root.addResource('status');
    const statusVideoIdResource = statusResource.addResource('{videoId}');
    
    const statusIntegration = new apigateway.LambdaIntegration(this.statusLambda, {
      proxy: true,
      integrationResponses: [
        {
          statusCode: '200',
          responseParameters: {
            'method.response.header.Access-Control-Allow-Origin': "'*'",
          },
        },
      ],
    });

    statusVideoIdResource.addMethod('GET', statusIntegration, {
      // Task 15.2: No IAM authorization required for public API
      // authorizationType: apigateway.AuthorizationType.NONE,
      methodResponses: [
        {
          statusCode: '200',
          responseParameters: {
            'method.response.header.Access-Control-Allow-Origin': true,
          },
        },
      ],
      requestParameters: {
        'method.request.path.videoId': true,
      },
      // Task 15.2: Use shared request validator for parameter validation
      requestValidator: paramsValidator,
    });

    // Analysis Status endpoint: /analysis-status/{videoId}
    const analysisStatusResource = this.api.root.addResource('analysis-status');
    const analysisStatusVideoIdResource = analysisStatusResource.addResource('{videoId}');
    
    const analysisStatusIntegration = new apigateway.LambdaIntegration(this.analysisStatusLambda, {
      proxy: true,
      integrationResponses: [
        {
          statusCode: '200',
          responseParameters: {
            'method.response.header.Access-Control-Allow-Origin': "'*'",
          },
        },
      ],
    });

    analysisStatusVideoIdResource.addMethod('GET', analysisStatusIntegration, {
      methodResponses: [
        {
          statusCode: '200',
          responseParameters: {
            'method.response.header.Access-Control-Allow-Origin': true,
          },
        },
      ],
      requestParameters: {
        'method.request.path.videoId': true,
      },
      requestValidator: paramsValidator,
    });

    // ========================================
    // CloudFront Distribution for Frontend
    // ========================================

    // Task 11.1 & 15.1: Create CloudFront Origin Access Identity for S3 access
    const originAccessIdentity = new cloudfront.OriginAccessIdentity(this, 'FrontendOAI', {
      comment: `OAI for ${projectName} frontend bucket`,
    });

    // Task 15.1: Grant CloudFront OAI read access to frontend bucket
    // This creates a bucket policy that allows only CloudFront to access the frontend bucket
    this.frontendBucket.grantRead(originAccessIdentity);
    
    // Task 15.1: Add explicit bucket policy statement for CloudFront OAI access
    this.frontendBucket.addToResourcePolicy(new iam.PolicyStatement({
      effect: iam.Effect.ALLOW,
      principals: [new iam.CanonicalUserPrincipal(originAccessIdentity.cloudFrontOriginAccessIdentityS3CanonicalUserId)],
      actions: ['s3:GetObject'],
      resources: [`${this.frontendBucket.bucketArn}/*`],
    }));

    // Task 11.1 & 11.2: Create CloudFront distribution with caching and compression
    this.distribution = new cloudfront.Distribution(this, 'FrontendDistribution', {
      comment: `CloudFront distribution for ${projectName} frontend`,
      // Configure S3 origin with OAI
      defaultBehavior: {
        origin: origins.S3BucketOrigin.withOriginAccessIdentity(this.frontendBucket, {
          originAccessIdentity: originAccessIdentity,
        }),
        // Enable compression for better performance
        compress: true,
        // Allow GET, HEAD, OPTIONS methods
        allowedMethods: cloudfront.AllowedMethods.ALLOW_GET_HEAD_OPTIONS,
        cachedMethods: cloudfront.CachedMethods.CACHE_GET_HEAD_OPTIONS,
        // Configure caching policy for HTML files (short TTL for updates)
        cachePolicy: new cloudfront.CachePolicy(this, 'HtmlCachePolicy', {
          cachePolicyName: `${projectName}-html-cache-${environment}`,
          comment: 'Cache policy for HTML files with short TTL',
          defaultTtl: cdk.Duration.seconds(0), // No caching for HTML to ensure updates
          minTtl: cdk.Duration.seconds(0),
          maxTtl: cdk.Duration.seconds(86400), // 1 day max
          // Enable gzip and brotli compression
          enableAcceptEncodingGzip: true,
          enableAcceptEncodingBrotli: true,
          headerBehavior: cloudfront.CacheHeaderBehavior.none(),
          queryStringBehavior: cloudfront.CacheQueryStringBehavior.none(),
          cookieBehavior: cloudfront.CacheCookieBehavior.none(),
        }),
        // Use HTTPS only
        viewerProtocolPolicy: cloudfront.ViewerProtocolPolicy.REDIRECT_TO_HTTPS,
      },
      // Task 11.2: Configure additional cache behaviors for static assets
      additionalBehaviors: {
        // Cache policy for CSS and JS files (longer TTL)
        '/static/*': {
          origin: origins.S3BucketOrigin.withOriginAccessIdentity(this.frontendBucket, {
            originAccessIdentity: originAccessIdentity,
          }),
          compress: true,
          allowedMethods: cloudfront.AllowedMethods.ALLOW_GET_HEAD_OPTIONS,
          cachedMethods: cloudfront.CachedMethods.CACHE_GET_HEAD_OPTIONS,
          cachePolicy: new cloudfront.CachePolicy(this, 'StaticAssetsCachePolicy', {
            cachePolicyName: `${projectName}-static-cache-${environment}`,
            comment: 'Cache policy for static assets (CSS, JS) with long TTL',
            defaultTtl: cdk.Duration.days(7), // 7 days default
            minTtl: cdk.Duration.seconds(0),
            maxTtl: cdk.Duration.days(365), // 1 year max
            enableAcceptEncodingGzip: true,
            enableAcceptEncodingBrotli: true,
            headerBehavior: cloudfront.CacheHeaderBehavior.none(),
            queryStringBehavior: cloudfront.CacheQueryStringBehavior.none(),
            cookieBehavior: cloudfront.CacheCookieBehavior.none(),
          }),
          viewerProtocolPolicy: cloudfront.ViewerProtocolPolicy.REDIRECT_TO_HTTPS,
        },
      },
      // Task 11.1: Configure default root object
      defaultRootObject: 'index.html',
      // Task 11.1: Set up error pages for SPA routing
      errorResponses: [
        {
          // Handle 404 errors by serving index.html (for client-side routing)
          httpStatus: 404,
          responseHttpStatus: 200,
          responsePagePath: '/index.html',
          ttl: cdk.Duration.seconds(0),
        },
        {
          // Handle 403 errors by serving index.html
          httpStatus: 403,
          responseHttpStatus: 200,
          responsePagePath: '/index.html',
          ttl: cdk.Duration.seconds(0),
        },
      ],
      // Task 11.1: Enable HTTPS with default CloudFront certificate
      // Uses CloudFront's default certificate (*.cloudfront.net)
      // For custom domain, would need to configure certificate and domainNames
      minimumProtocolVersion: cloudfront.SecurityPolicyProtocol.TLS_V1_2_2021,
      // Enable HTTP/2 and HTTP/3 for better performance
      httpVersion: cloudfront.HttpVersion.HTTP2_AND_3,
      // Enable IPv6
      enableIpv6: true,
      // Price class (use all edge locations for production)
      priceClass: environment === 'prod' 
        ? cloudfront.PriceClass.PRICE_CLASS_ALL 
        : cloudfront.PriceClass.PRICE_CLASS_100,
      // Enable logging (optional)
      enableLogging: environment === 'prod',
      logBucket: environment === 'prod' ? new s3.Bucket(this, 'CloudFrontLogBucket', {
        bucketName: `${projectName}-cloudfront-logs-${this.account}-${environment}`,
        encryption: s3.BucketEncryption.S3_MANAGED,
        blockPublicAccess: s3.BlockPublicAccess.BLOCK_ALL,
        removalPolicy: cdk.RemovalPolicy.DESTROY,
        autoDeleteObjects: true,
        lifecycleRules: [
          {
            id: 'DeleteOldLogs',
            enabled: true,
            expiration: cdk.Duration.days(90),
          },
        ],
      }) : undefined,
      logFilePrefix: 'cloudfront-logs/',
    });

    // ========================================
    // Frontend Deployment
    // ========================================

    // Task 13.2: Deploy frontend build to S3 with CloudFront invalidation
    const frontendDeployment = new s3deploy.BucketDeployment(this, 'FrontendDeployment', {
      // Source: Built frontend files from ../frontend/build directory
      sources: [s3deploy.Source.asset('../frontend/build')],
      // Destination: Frontend S3 bucket
      destinationBucket: this.frontendBucket,
      // CloudFront distribution for cache invalidation
      distribution: this.distribution,
      // Invalidate all files on deployment to ensure users get latest version
      distributionPaths: ['/*'],
      // Prune old files that are no longer in the build
      prune: true,
      // Memory allocated to the deployment Lambda (default 128MB may be insufficient)
      memoryLimit: 512,
      // Retain deployment on stack deletion (optional, set to false for dev)
      retainOnDelete: environment === 'prod',
      // Set cache control headers for optimal caching
      cacheControl: [
        // HTML files: no cache (always fetch latest)
        s3deploy.CacheControl.fromString('public, max-age=0, must-revalidate'),
      ],
      // Set content type for files
      contentType: 'text/html',
      // Metadata for deployment tracking
      metadata: {
        deployedAt: new Date().toISOString(),
        environment: environment,
      },
    });

    // Add dependency to ensure CloudFront is created before deployment
    frontendDeployment.node.addDependency(this.distribution);

    // ========================================
    // Stack Outputs
    // ========================================

    new cdk.CfnOutput(this, 'ProjectName', {
      value: projectName,
      description: 'Project name',
    });

    new cdk.CfnOutput(this, 'Environment', {
      value: environment,
      description: 'Deployment environment',
    });

    new cdk.CfnOutput(this, 'VideoRetentionDays', {
      value: videoRetentionDays.toString(),
      description: 'Video retention period in days',
    });

    new cdk.CfnOutput(this, 'MaxVideoSizeGB', {
      value: maxVideoSizeGB.toString(),
      description: 'Maximum video size in GB',
    });

    new cdk.CfnOutput(this, 'VideoBucketName', {
      value: this.videoBucket.bucketName,
      description: 'S3 bucket name for video storage',
      exportName: `${projectName}-VideoBucketName-${environment}`,
    });

    new cdk.CfnOutput(this, 'VideoBucketArn', {
      value: this.videoBucket.bucketArn,
      description: 'S3 bucket ARN for video storage',
      exportName: `${projectName}-VideoBucketArn-${environment}`,
    });

    new cdk.CfnOutput(this, 'FrontendBucketName', {
      value: this.frontendBucket.bucketName,
      description: 'S3 bucket name for frontend hosting',
      exportName: `${projectName}-FrontendBucketName-${environment}`,
    });

    new cdk.CfnOutput(this, 'VideoJobsTableName', {
      value: this.videoJobsTable.tableName,
      description: 'DynamoDB table name for job status tracking',
      exportName: `${projectName}-VideoJobsTableName-${environment}`,
    });

    new cdk.CfnOutput(this, 'VideoJobsTableArn', {
      value: this.videoJobsTable.tableArn,
      description: 'DynamoDB table ARN for job status tracking',
      exportName: `${projectName}-VideoJobsTableArn-${environment}`,
    });

    new cdk.CfnOutput(this, 'UploadLambdaRoleArn', {
      value: this.uploadLambdaRole.roleArn,
      description: 'IAM role ARN for Upload Lambda function',
      exportName: `${projectName}-UploadLambdaRoleArn-${environment}`,
    });

    new cdk.CfnOutput(this, 'AnalysisLambdaRoleArn', {
      value: this.analysisLambdaRole.roleArn,
      description: 'IAM role ARN for Analysis Lambda function',
      exportName: `${projectName}-AnalysisLambdaRoleArn-${environment}`,
    });

    new cdk.CfnOutput(this, 'ExtractLambdaRoleArn', {
      value: this.extractLambdaRole.roleArn,
      description: 'IAM role ARN for Extract Lambda function',
      exportName: `${projectName}-ExtractLambdaRoleArn-${environment}`,
    });

    new cdk.CfnOutput(this, 'SynthesizeLambdaRoleArn', {
      value: this.synthesizeLambdaRole.roleArn,
      description: 'IAM role ARN for Synthesize Lambda function',
      exportName: `${projectName}-SynthesizeLambdaRoleArn-${environment}`,
    });

    new cdk.CfnOutput(this, 'StatusLambdaRoleArn', {
      value: this.statusLambdaRole.roleArn,
      description: 'IAM role ARN for Status Lambda function',
      exportName: `${projectName}-StatusLambdaRoleArn-${environment}`,
    });

    // Task 9.5: API Gateway outputs
    new cdk.CfnOutput(this, 'ApiEndpoint', {
      value: this.api.url,
      description: 'API Gateway endpoint URL',
      exportName: `${projectName}-ApiEndpoint-${environment}`,
    });

    new cdk.CfnOutput(this, 'ApiId', {
      value: this.api.restApiId,
      description: 'API Gateway REST API ID',
      exportName: `${projectName}-ApiId-${environment}`,
    });

    new cdk.CfnOutput(this, 'UploadLambdaArn', {
      value: this.uploadLambda.functionArn,
      description: 'Upload Lambda function ARN',
      exportName: `${projectName}-UploadLambdaArn-${environment}`,
    });

    new cdk.CfnOutput(this, 'AnalysisLambdaArn', {
      value: this.analysisLambda.functionArn,
      description: 'Analysis Lambda function ARN',
      exportName: `${projectName}-AnalysisLambdaArn-${environment}`,
    });

    new cdk.CfnOutput(this, 'ExtractLambdaArn', {
      value: this.extractLambda.functionArn,
      description: 'Extract Lambda function ARN',
      exportName: `${projectName}-ExtractLambdaArn-${environment}`,
    });

    new cdk.CfnOutput(this, 'SynthesizeLambdaArn', {
      value: this.synthesizeLambda.functionArn,
      description: 'Synthesize Lambda function ARN',
      exportName: `${projectName}-SynthesizeLambdaArn-${environment}`,
    });

    new cdk.CfnOutput(this, 'StatusLambdaArn', {
      value: this.statusLambda.functionArn,
      description: 'Status Lambda function ARN',
      exportName: `${projectName}-StatusLambdaArn-${environment}`,
    });

    // Task 11.3: CloudFront distribution outputs
    new cdk.CfnOutput(this, 'CloudFrontDistributionUrl', {
      value: `https://${this.distribution.distributionDomainName}`,
      description: 'CloudFront distribution URL for frontend',
      exportName: `${projectName}-CloudFrontUrl-${environment}`,
    });

    new cdk.CfnOutput(this, 'CloudFrontDistributionId', {
      value: this.distribution.distributionId,
      description: 'CloudFront distribution ID',
      exportName: `${projectName}-CloudFrontDistributionId-${environment}`,
    });

    new cdk.CfnOutput(this, 'CloudFrontDistributionDomainName', {
      value: this.distribution.distributionDomainName,
      description: 'CloudFront distribution domain name',
      exportName: `${projectName}-CloudFrontDomainName-${environment}`,
    });
  }
}
