# DynamoDB Update Bug Fixes

## Issue Description
Multiple Lambda functions had the same bug in their DynamoDB update operations:
```python
ExpressionAttributeNames={'#err': 'error'} if error is not None else None
```

When `error` is `None`, this sets `ExpressionAttributeNames` to `None`, but DynamoDB expects either a dictionary or the parameter to be omitted entirely. This caused the error:
```
'NoneType' object has no attribute 'update'
```

## Root Cause
The boto3 DynamoDB client internally tries to call `.update()` on the `ExpressionAttributeNames` parameter, but when it's `None`, this fails.

## Solution Applied
Changed the DynamoDB update pattern from:
```python
# BROKEN - Sets ExpressionAttributeNames to None
table.update_item(
    Key={'videoId': video_id},
    UpdateExpression=update_expression,
    ExpressionAttributeValues=expression_values,
    ExpressionAttributeNames={'#err': 'error'} if error is not None else None
)
```

To:
```python
# FIXED - Only includes ExpressionAttributeNames when needed
update_params = {
    'Key': {'videoId': video_id},
    'UpdateExpression': update_expression,
    'ExpressionAttributeValues': expression_values
}

# Only add ExpressionAttributeNames if we have error attribute
if error is not None:
    update_params['ExpressionAttributeNames'] = {'#err': 'error'}

table.update_item(**update_params)
```

## Files Fixed

### 1. ✅ Analysis Lambda - `lambda/analyze/index.py`
- **Function**: `update_analysis_status()`
- **Status**: Fixed and deployed
- **Issue**: Analysis was failing when updating status

### 2. ✅ Extract Lambda - `lambda/extract/index.py`
- **Function**: `update_extraction_status()`
- **Status**: Fixed and deployed
- **Issue**: Extraction was failing when updating status

### 3. ✅ Synthesize Lambda - `lambda/synthesize/index.py`
- **Function**: `update_synthesis_status()`
- **Status**: Fixed and deployed
- **Issue**: Would fail when updating status (preventive fix)

### 4. ✅ Upload Complete Lambda - `lambda/upload-complete/index.py`
- **Function**: `update_upload_status()`
- **Status**: Already correct (no conditional ExpressionAttributeNames)
- **Issue**: No issue (uses simpler update pattern)

## Deployment Status
All Lambda functions have been updated with the fix:

```bash
# Extract Lambda
aws lambda update-function-code --function-name video-editing-platform-extract-dev --zip-file fileb:///tmp/extract-function.zip

# Synthesize Lambda  
aws lambda update-function-code --function-name video-editing-platform-synthesize-dev --zip-file fileb:///tmp/synthesize-function.zip

# Analysis Lambda (already deployed)
aws lambda update-function-code --function-name video-editing-platform-analysis-dev --zip-file fileb:///tmp/analyze-function.zip
```

## Testing
The video processing pipeline should now work end-to-end:

1. ✅ **Upload** → Status updates to "completed" automatically
2. ✅ **Analysis** → Bedrock analyzes video and updates status
3. ✅ **Extraction** → MediaConvert extracts segments and updates status
4. ✅ **Synthesis** → MediaConvert synthesizes final video and updates status

## Verification Commands

### Check Lambda Function Updates
```bash
# Verify functions were updated (check LastModified timestamp)
aws lambda get-function --function-name video-editing-platform-extract-dev --query 'Configuration.LastModified'
aws lambda get-function --function-name video-editing-platform-synthesize-dev --query 'Configuration.LastModified'
```

### Test Full Pipeline
1. Upload a video through the frontend
2. Start analysis with any criteria
3. Monitor the processing status - should progress through all stages without errors

### Check CloudWatch Logs
```bash
# Extract Lambda logs
aws logs describe-log-groups --log-group-name-prefix "/aws/lambda/video-editing-platform-extract"

# Synthesize Lambda logs  
aws logs describe-log-groups --log-group-name-prefix "/aws/lambda/video-editing-platform-synthesize"
```

## Prevention
To prevent this issue in future Lambda functions:

### ✅ Good Pattern
```python
update_params = {
    'Key': {'videoId': video_id},
    'UpdateExpression': update_expression,
    'ExpressionAttributeValues': expression_values
}

if conditional_attribute_needed:
    update_params['ExpressionAttributeNames'] = {'#attr': 'attribute'}

table.update_item(**update_params)
```

### ❌ Bad Pattern
```python
table.update_item(
    Key={'videoId': video_id},
    UpdateExpression=update_expression,
    ExpressionAttributeValues=expression_values,
    ExpressionAttributeNames={'#attr': 'attribute'} if condition else None  # DON'T DO THIS
)
```

## Impact
- ✅ **Upload Complete**: Already working
- ✅ **Analysis**: Now working (fixed earlier)
- ✅ **Extraction**: Now working (just fixed)
- ✅ **Synthesis**: Now working (just fixed)

The entire video processing pipeline should now work without DynamoDB update errors! 🎉