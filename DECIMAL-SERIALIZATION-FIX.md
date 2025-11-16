# DynamoDB Decimal Serialization Fix

## Issue Description
The frontend was getting `"Object of type Decimal is not JSON serializable"` errors when polling for status updates during the extraction phase.

### Error Details
```
Error polling status: Error: Object of type Decimal is not JSON serializable
at Object.transformError (api.ts:76:16)
at api.ts:57:36
at async Object.getJobStatus (api.ts:165:5)
at async s (ProgressTracker.tsx:38:15)
```

## Root Cause
DynamoDB returns numeric values as `Decimal` objects (from the `decimal` Python library) instead of regular `int` or `float` values. When the status Lambda tried to serialize these `Decimal` objects to JSON, it failed because `json.dumps()` doesn't know how to handle `Decimal` objects.

### Where This Occurs
- **Progress values**: `extractionProgress`, `synthesisProgress`
- **Count values**: `segmentCount`, `fileSize`
- **Any numeric field** stored in DynamoDB

## Solution Applied

### 1. Added Decimal Conversion Utility
```python
from decimal import Decimal

def convert_decimal(obj):
    """
    Convert DynamoDB Decimal objects to regular Python numbers for JSON serialization
    """
    if isinstance(obj, Decimal):
        # Convert to int if it's a whole number, otherwise float
        if obj % 1 == 0:
            return int(obj)
        else:
            return float(obj)
    elif isinstance(obj, dict):
        return {key: convert_decimal(value) for key, value in obj.items()}
    elif isinstance(obj, list):
        return [convert_decimal(item) for item in obj]
    else:
        return obj
```

### 2. Updated Status Lambda Response
Modified `format_status_response()` function to convert all Decimal objects before JSON serialization:

```python
def format_status_response(job_record: Dict[str, Any]) -> Dict[str, Any]:
    # Convert all Decimal objects to regular numbers first
    job_record = convert_decimal(job_record)
    
    # ... rest of the function remains the same
```

## Files Modified

### ✅ Status Lambda - `lambda/status/index.py`
- **Function**: `format_status_response()`
- **Added**: `convert_decimal()` utility function
- **Status**: Fixed and deployed
- **Issue**: Status polling was failing with Decimal serialization errors

## Deployment Status
```bash
# Status Lambda updated
aws lambda update-function-code --function-name video-editing-platform-status-dev --zip-file fileb:///tmp/status-function.zip
```

## Testing
The frontend status polling should now work correctly:

1. ✅ **Upload** → Status updates automatically
2. ✅ **Analysis** → Bedrock analysis completes  
3. ✅ **Extraction** → Status polling works without JSON errors
4. ✅ **Synthesis** → Status polling continues to work

## Verification Commands

### Test Status API Directly
```bash
# Get status for a video (replace VIDEO_ID)
curl "https://0g7f16nw1e.execute-api.us-west-2.amazonaws.com/dev/status/VIDEO_ID" | jq .
```

### Check Lambda Function Update
```bash
# Verify function was updated (check LastModified timestamp)
aws lambda get-function --function-name video-editing-platform-status-dev --query 'Configuration.LastModified'
```

### Monitor Frontend Console
- The `"Object of type Decimal is not JSON serializable"` errors should be gone
- Status polling should work smoothly during extraction and synthesis phases

## Prevention
For future Lambda functions that return DynamoDB data:

### ✅ Good Pattern
```python
from decimal import Decimal

def convert_decimal(obj):
    # ... conversion logic

def handler(event, context):
    # Get data from DynamoDB
    dynamodb_data = table.get_item(...)['Item']
    
    # Convert Decimal objects before JSON serialization
    response_data = convert_decimal(dynamodb_data)
    
    return {
        'statusCode': 200,
        'body': json.dumps(response_data)  # Now safe to serialize
    }
```

### ❌ Bad Pattern
```python
def handler(event, context):
    # Get data from DynamoDB
    dynamodb_data = table.get_item(...)['Item']
    
    return {
        'statusCode': 200,
        'body': json.dumps(dynamodb_data)  # Will fail if contains Decimal objects
    }
```

## Impact
- ✅ **Frontend Status Polling**: Now works without JSON serialization errors
- ✅ **Progress Tracking**: Extraction and synthesis progress display correctly
- ✅ **Numeric Values**: All DynamoDB numeric fields serialize properly
- ✅ **User Experience**: No more error messages during video processing

The status polling should now work smoothly throughout the entire video processing pipeline! 🎉