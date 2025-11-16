#!/bin/bash

echo "🧪 Testing Upload Complete Functionality"

PROJECT_NAME="video-editing-platform"
ENVIRONMENT="dev"
ACCOUNT_ID="993602015689"

FUNCTION_NAME="${PROJECT_NAME}-upload-complete-${ENVIRONMENT}"
TABLE_NAME="${PROJECT_NAME}-video-jobs-${ENVIRONMENT}"

echo "📋 Testing Configuration:"
echo "  Function: $FUNCTION_NAME"
echo "  Table: $TABLE_NAME"
echo ""

# Test 1: Check if Lambda function exists and is active
echo "🔍 Test 1: Lambda Function Status"
if aws lambda get-function --function-name $FUNCTION_NAME >/dev/null 2>&1; then
    STATE=$(aws lambda get-function --function-name $FUNCTION_NAME --query 'Configuration.State' --output text)
    echo "  ✅ Function exists - State: $STATE"
else
    echo "  ❌ Function does not exist"
    exit 1
fi

# Test 2: Test Lambda function with mock S3 event
echo ""
echo "🔍 Test 2: Lambda Function Execution"

# Create a test video ID
TEST_VIDEO_ID="test-$(date +%s)"

# First, create a test DynamoDB record
echo "  📝 Creating test DynamoDB record..."
aws dynamodb put-item \
    --table-name $TABLE_NAME \
    --item "{
        \"videoId\": {\"S\": \"$TEST_VIDEO_ID\"},
        \"fileName\": {\"S\": \"test-upload.mp4\"},
        \"uploadStatus\": {\"S\": \"processing\"},
        \"createdAt\": {\"S\": \"$(date -u +%Y-%m-%dT%H:%M:%SZ)\"},
        \"updatedAt\": {\"S\": \"$(date -u +%Y-%m-%dT%H:%M:%SZ)\"}
    }" >/dev/null 2>&1

if [ $? -eq 0 ]; then
    echo "  ✅ Test record created with uploadStatus: processing"
else
    echo "  ❌ Failed to create test record"
    exit 1
fi

# Create mock S3 event
cat > /tmp/test-s3-event.json << EOF
{
    "Records": [
        {
            "eventSource": "aws:s3",
            "eventName": "ObjectCreated:Put",
            "s3": {
                "bucket": {"name": "test-bucket"},
                "object": {"key": "$TEST_VIDEO_ID/original.mp4"}
            }
        }
    ]
}
EOF

# Invoke Lambda function
echo "  🚀 Invoking Lambda function..."
aws lambda invoke \
    --function-name $FUNCTION_NAME \
    --payload file:///tmp/test-s3-event.json \
    /tmp/lambda-response.json >/dev/null 2>&1

if [ $? -eq 0 ]; then
    echo "  ✅ Lambda invocation successful"
    
    # Check if there were any errors
    if grep -q "errorMessage" /tmp/lambda-response.json 2>/dev/null; then
        echo "  ⚠️  Lambda returned an error:"
        cat /tmp/lambda-response.json | jq '.errorMessage' 2>/dev/null || cat /tmp/lambda-response.json
    else
        echo "  ✅ Lambda executed without errors"
    fi
else
    echo "  ❌ Lambda invocation failed"
    exit 1
fi

# Test 3: Check if DynamoDB was updated
echo ""
echo "🔍 Test 3: DynamoDB Update Verification"

sleep 2  # Give DynamoDB a moment to update

UPLOAD_STATUS=$(aws dynamodb get-item \
    --table-name $TABLE_NAME \
    --key "{\"videoId\": {\"S\": \"$TEST_VIDEO_ID\"}}" \
    --query 'Item.uploadStatus.S' \
    --output text 2>/dev/null)

if [ "$UPLOAD_STATUS" = "completed" ]; then
    echo "  ✅ DynamoDB updated successfully: uploadStatus = completed"
else
    echo "  ❌ DynamoDB not updated. Current status: $UPLOAD_STATUS"
    echo "  📋 Full record:"
    aws dynamodb get-item \
        --table-name $TABLE_NAME \
        --key "{\"videoId\": {\"S\": \"$TEST_VIDEO_ID\"}}" \
        --output json | jq '.Item' 2>/dev/null || echo "  (Unable to retrieve record)"
fi

# Cleanup: Remove test record
echo ""
echo "🧹 Cleaning up test record..."
aws dynamodb delete-item \
    --table-name $TABLE_NAME \
    --key "{\"videoId\": {\"S\": \"$TEST_VIDEO_ID\"}}" >/dev/null 2>&1

if [ $? -eq 0 ]; then
    echo "  ✅ Test record cleaned up"
else
    echo "  ⚠️  Failed to clean up test record (videoId: $TEST_VIDEO_ID)"
fi

# Test 4: Check S3 notification configuration
echo ""
echo "🔍 Test 4: S3 Notification Configuration"

BUCKET_NAME="${PROJECT_NAME}-videos-${ACCOUNT_ID}-${ENVIRONMENT}"
NOTIFICATION_CONFIG=$(aws s3api get-bucket-notification-configuration --bucket $BUCKET_NAME 2>/dev/null)

if echo "$NOTIFICATION_CONFIG" | grep -q "LambdaFunctionConfigurations"; then
    echo "  ✅ S3 notification configuration exists"
    
    # Check if it points to the correct Lambda
    LAMBDA_ARN=$(echo "$NOTIFICATION_CONFIG" | jq -r '.LambdaFunctionConfigurations[0].LambdaFunctionArn' 2>/dev/null)
    if echo "$LAMBDA_ARN" | grep -q "$FUNCTION_NAME"; then
        echo "  ✅ Notification points to correct Lambda function"
    else
        echo "  ⚠️  Notification points to different Lambda: $LAMBDA_ARN"
    fi
else
    echo "  ❌ S3 notification configuration missing"
fi

# Final summary
echo ""
echo "📊 Test Summary:"
echo "  Lambda Function: $([ "$STATE" = "Active" ] && echo "✅" || echo "❌")"
echo "  Lambda Execution: $([ $? -eq 0 ] && echo "✅" || echo "❌")"
echo "  DynamoDB Update: $([ "$UPLOAD_STATUS" = "completed" ] && echo "✅" || echo "❌")"
echo "  S3 Notification: $(echo "$NOTIFICATION_CONFIG" | grep -q "LambdaFunctionConfigurations" && echo "✅" || echo "❌")"

if [ "$UPLOAD_STATUS" = "completed" ] && echo "$NOTIFICATION_CONFIG" | grep -q "LambdaFunctionConfigurations"; then
    echo ""
    echo "🎉 All tests passed! Upload Complete functionality is working correctly."
    echo ""
    echo "📝 What happens now:"
    echo "  1. User uploads video → S3 presigned POST"
    echo "  2. S3 upload completes → Triggers $FUNCTION_NAME"
    echo "  3. Lambda updates DynamoDB → uploadStatus: 'completed'"
    echo "  4. Analysis can start immediately"
else
    echo ""
    echo "⚠️  Some tests failed. Check the output above for details."
    echo "   Run './scripts/deploy-upload-complete.sh' to fix any issues."
fi

# Cleanup temp files
rm -f /tmp/test-s3-event.json /tmp/lambda-response.json

echo ""
echo "✨ Testing completed!"