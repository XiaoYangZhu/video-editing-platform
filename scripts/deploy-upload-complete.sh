#!/bin/bash

echo "🚀 Deploying Upload Complete Lambda and S3 Event Notification"

PROJECT_NAME="video-editing-platform"
ENVIRONMENT="dev"
REGION="us-west-2"
ACCOUNT_ID="993602015689"

# Function and role names
FUNCTION_NAME="${PROJECT_NAME}-upload-complete-${ENVIRONMENT}"
ROLE_NAME="${PROJECT_NAME}-upload-complete-lambda-role-${ENVIRONMENT}"
TABLE_NAME="${PROJECT_NAME}-video-jobs-${ENVIRONMENT}"
BUCKET_NAME="${PROJECT_NAME}-videos-${ACCOUNT_ID}-${ENVIRONMENT}"

echo "📋 Configuration:"
echo "  Function: $FUNCTION_NAME"
echo "  Role: $ROLE_NAME"
echo "  Table: $TABLE_NAME"
echo "  Bucket: $BUCKET_NAME"
echo ""

# Check if function already exists
if aws lambda get-function --function-name $FUNCTION_NAME >/dev/null 2>&1; then
    echo "✅ Lambda function already exists"
else
    echo "❌ Lambda function does not exist - will be created by CDK"
fi

# Check if role exists
if aws iam get-role --role-name $ROLE_NAME >/dev/null 2>&1; then
    echo "✅ IAM role already exists"
else
    echo "❌ IAM role does not exist - will be created by CDK"
fi

# Check S3 notification configuration
echo ""
echo "🔍 Checking S3 notification configuration..."
NOTIFICATION_CONFIG=$(aws s3api get-bucket-notification-configuration --bucket $BUCKET_NAME 2>/dev/null)

if echo "$NOTIFICATION_CONFIG" | grep -q "LambdaFunctionConfigurations"; then
    echo "✅ S3 notification configuration exists"
    echo "$NOTIFICATION_CONFIG" | jq '.LambdaFunctionConfigurations[0].LambdaFunctionArn' 2>/dev/null || echo "  (Unable to parse configuration)"
else
    echo "❌ S3 notification configuration missing"
    echo ""
    echo "🔧 Creating S3 notification configuration..."
    
    # Create notification configuration
    cat > /tmp/s3-notification-config.json << EOF
{
    "LambdaFunctionConfigurations": [
        {
            "Id": "upload-complete-notification",
            "LambdaFunctionArn": "arn:aws:lambda:${REGION}:${ACCOUNT_ID}:function:${FUNCTION_NAME}",
            "Events": ["s3:ObjectCreated:*"],
            "Filter": {
                "Key": {
                    "FilterRules": [
                        {
                            "Name": "suffix",
                            "Value": "/original.mp4"
                        }
                    ]
                }
            }
        }
    ]
}
EOF

    # Add Lambda permission for S3 to invoke the function
    aws lambda add-permission \
        --function-name $FUNCTION_NAME \
        --principal s3.amazonaws.com \
        --action lambda:InvokeFunction \
        --source-arn arn:aws:s3:::$BUCKET_NAME \
        --statement-id s3-upload-trigger \
        >/dev/null 2>&1 || echo "  (Permission may already exist)"

    # Apply S3 notification configuration
    if aws s3api put-bucket-notification-configuration \
        --bucket $BUCKET_NAME \
        --notification-configuration file:///tmp/s3-notification-config.json; then
        echo "✅ S3 notification configuration created successfully"
    else
        echo "❌ Failed to create S3 notification configuration"
        exit 1
    fi
fi

echo ""
echo "🧪 Testing upload-complete Lambda function..."

# Test the Lambda function with a sample S3 event
cat > /tmp/test-s3-event.json << 'EOF'
{
    "Records": [
        {
            "eventSource": "aws:s3",
            "eventName": "ObjectCreated:Put",
            "s3": {
                "bucket": {"name": "test-bucket"},
                "object": {"key": "test-video-id/original.mp4"}
            }
        }
    ]
}
EOF

if aws lambda invoke \
    --function-name $FUNCTION_NAME \
    --payload file:///tmp/test-s3-event.json \
    /tmp/lambda-response.json >/dev/null 2>&1; then
    echo "✅ Lambda function test successful"
    
    # Check for errors in the response
    if grep -q "errorMessage" /tmp/lambda-response.json 2>/dev/null; then
        echo "⚠️  Lambda function returned an error:"
        cat /tmp/lambda-response.json | jq '.errorMessage' 2>/dev/null || cat /tmp/lambda-response.json
    fi
else
    echo "❌ Lambda function test failed"
fi

echo ""
echo "📊 Final Status Check:"

# Verify everything is working
FUNCTION_EXISTS=$(aws lambda get-function --function-name $FUNCTION_NAME >/dev/null 2>&1 && echo "✅" || echo "❌")
ROLE_EXISTS=$(aws iam get-role --role-name $ROLE_NAME >/dev/null 2>&1 && echo "✅" || echo "❌")
S3_CONFIG_EXISTS=$(aws s3api get-bucket-notification-configuration --bucket $BUCKET_NAME 2>/dev/null | grep -q "LambdaFunctionConfigurations" && echo "✅" || echo "❌")

echo "  Lambda Function: $FUNCTION_EXISTS"
echo "  IAM Role: $ROLE_EXISTS"
echo "  S3 Notification: $S3_CONFIG_EXISTS"

if [[ "$FUNCTION_EXISTS" == "✅" && "$ROLE_EXISTS" == "✅" && "$S3_CONFIG_EXISTS" == "✅" ]]; then
    echo ""
    echo "🎉 Upload Complete functionality is fully deployed and configured!"
    echo ""
    echo "📝 How it works:"
    echo "  1. User uploads video → S3 presigned POST"
    echo "  2. S3 upload completes → Triggers Lambda function"
    echo "  3. Lambda function → Updates DynamoDB uploadStatus to 'completed'"
    echo "  4. Analysis can proceed immediately"
else
    echo ""
    echo "⚠️  Some components are missing. Run 'npm run deploy' in the cdk directory to deploy missing resources."
fi

# Cleanup temp files
rm -f /tmp/s3-notification-config.json /tmp/test-s3-event.json /tmp/lambda-response.json

echo ""
echo "✨ Deployment script completed!"