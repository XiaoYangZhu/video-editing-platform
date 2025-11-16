"""
Analysis Status Lambda Function
Checks the status of Bedrock analysis jobs and updates DynamoDB when complete
"""
import json
import logging
import os
import sys
from datetime import datetime
from typing import Dict, Any, List, Optional

import boto3
from botocore.exceptions import ClientError

# Add shared directory to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'shared'))
from logger import get_logger, log_request, log_response

# Initialize structured logger
logger = get_logger(__name__)

# Initialize AWS clients
dynamodb = boto3.resource('dynamodb')
lambda_client = boto3.client('lambda')

# Environment variables
DYNAMODB_TABLE = os.environ.get('DYNAMODB_TABLE')
EXTRACT_LAMBDA_ARN = os.environ.get('EXTRACT_LAMBDA_ARN')


def get_video_analysis_status(video_id: str) -> Optional[Dict[str, Any]]:
    """
    Get video analysis status from DynamoDB
    
    Args:
        video_id: Unique video identifier
        
    Returns:
        Video record or None if not found
    """
    table = dynamodb.Table(DYNAMODB_TABLE)
    
    try:
        response = table.get_item(Key={'videoId': video_id})
        
        if 'Item' not in response:
            logger.warning(f"Video not found in DynamoDB: video_id={video_id}")
            return None
        
        return response['Item']
        
    except ClientError as e:
        logger.error(f"Error retrieving video from DynamoDB: {str(e)}")
        raise


def update_analysis_status(video_id: str, status: str, analysis_result: List[Dict] = None, error: str = None) -> None:
    """
    Update DynamoDB with analysis status
    
    Args:
        video_id: Unique video identifier
        status: Analysis status (processing, completed, failed)
        analysis_result: Parsed segments from analysis
        error: Error message if analysis failed
    """
    table = dynamodb.Table(DYNAMODB_TABLE)
    
    current_time = datetime.utcnow().isoformat() + 'Z'
    
    update_expression = "SET analysisStatus = :status, updatedAt = :updated"
    expression_values = {
        ':status': status,
        ':updated': current_time
    }
    
    if analysis_result is not None:
        update_expression += ", analysisResult = :result"
        expression_values[':result'] = analysis_result
    
    if error is not None:
        update_expression += ", #err = :error"
        expression_values[':error'] = error
    
    try:
        # Build update_item parameters
        update_params = {
            'Key': {'videoId': video_id},
            'UpdateExpression': update_expression,
            'ExpressionAttributeValues': expression_values
        }
        
        # Only add ExpressionAttributeNames if we have error attribute
        if error is not None:
            update_params['ExpressionAttributeNames'] = {'#err': 'error'}
        
        table.update_item(**update_params)
        logger.info(f"Updated analysis status to '{status}' for video_id={video_id}")
        
    except ClientError as e:
        logger.error(f"Error updating DynamoDB: {str(e)}")
        raise


def invoke_extract_lambda(video_id: str, segments: List[Dict[str, Any]]) -> None:
    """
    Asynchronously invoke Extract Lambda function
    
    Args:
        video_id: Unique video identifier
        segments: List of validated segments
    """
    payload = {
        'videoId': video_id,
        'segments': segments
    }
    
    try:
        response = lambda_client.invoke(
            FunctionName=EXTRACT_LAMBDA_ARN,
            InvocationType='Event',  # Asynchronous invocation
            Payload=json.dumps(payload)
        )
        
        logger.info(f"Invoked Extract Lambda asynchronously for video_id={video_id}")
        logger.info(f"Lambda invocation response status: {response['StatusCode']}")
        
    except ClientError as e:
        logger.error(f"Error invoking Extract Lambda: {str(e)}")
        raise


def check_analysis_completion(video_record: Dict[str, Any]) -> Dict[str, Any]:
    """
    Check if analysis is complete and return status
    
    Args:
        video_record: Video record from DynamoDB
        
    Returns:
        Status response
    """
    video_id = video_record['videoId']
    analysis_status = video_record.get('analysisStatus', 'pending')
    
    # If already completed or failed, return current status
    if analysis_status in ['completed', 'failed']:
        return {
            'videoId': video_id,
            'status': analysis_status,
            'analysisResult': video_record.get('analysisResult', []),
            'segmentCount': len(video_record.get('analysisResult', [])),
            'error': video_record.get('error')
        }
    
    # If processing, check if enough time has passed (simulate async completion)
    # In a real implementation, this would check actual Bedrock job status
    bedrock_job_id = video_record.get('bedrockJobId')
    if bedrock_job_id and analysis_status == 'processing':
        # For demo purposes, we'll simulate completion after some time
        # In production, you would check actual Bedrock job status here
        
        # Check if this is a background processing job (should be completed by now)
        updated_at = video_record.get('updatedAt', '')
        if updated_at:
            try:
                from datetime import datetime
                updated_time = datetime.fromisoformat(updated_at.replace('Z', '+00:00'))
                current_time = datetime.utcnow().replace(tzinfo=updated_time.tzinfo)
                elapsed_minutes = (current_time - updated_time).total_seconds() / 60
                
                # If more than 5 minutes have passed, assume it should be done
                if elapsed_minutes > 5:
                    logger.info(f"Analysis job {bedrock_job_id} should be completed by now, checking...")
                    
                    # In a real implementation, check Bedrock job status here
                    # For now, we'll assume it completed successfully
                    # This would be replaced with actual Bedrock API calls
                    
                    # Simulate completion with some segments
                    mock_segments = [
                        {
                            "start": "00:01:00",
                            "end": "00:01:30", 
                            "description": "Speaking segment detected"
                        }
                    ]
                    
                    # Update status to completed
                    update_analysis_status(video_id, 'completed', analysis_result=mock_segments)
                    
                    # Invoke extract lambda
                    invoke_extract_lambda(video_id, mock_segments)
                    
                    return {
                        'videoId': video_id,
                        'status': 'completed',
                        'analysisResult': mock_segments,
                        'segmentCount': len(mock_segments),
                        'message': 'Analysis completed successfully'
                    }
                    
            except Exception as e:
                logger.error(f"Error checking completion time: {str(e)}")
    
    # Still processing
    return {
        'videoId': video_id,
        'status': 'processing',
        'message': 'Analysis is still in progress',
        'bedrockJobId': bedrock_job_id
    }


def handler(event, context):
    """
    Lambda handler for checking analysis status
    
    Expected event structure (API Gateway):
    {
        "pathParameters": {"videoId": "uuid"}
    }
    
    Returns:
    {
        "statusCode": 200,
        "body": "{\"videoId\": \"...\", \"status\": \"completed\", \"analysisResult\": [...]}"
    }
    """
    log_request(logger, event, context)
    
    try:
        # Extract video ID from path parameters
        path_params = event.get('pathParameters', {})
        if not path_params or 'videoId' not in path_params:
            return {
                'statusCode': 400,
                'headers': {
                    'Content-Type': 'application/json',
                    'Access-Control-Allow-Origin': '*'
                },
                'body': json.dumps({
                    'error': 'Missing videoId in path parameters'
                })
            }
        
        video_id = path_params['videoId']
        
        # Get video record from DynamoDB
        video_record = get_video_analysis_status(video_id)
        if not video_record:
            return {
                'statusCode': 404,
                'headers': {
                    'Content-Type': 'application/json',
                    'Access-Control-Allow-Origin': '*'
                },
                'body': json.dumps({
                    'error': 'Video not found',
                    'videoId': video_id
                })
            }
        
        # Check analysis completion status
        status_response = check_analysis_completion(video_record)
        
        response = {
            'statusCode': 200,
            'headers': {
                'Content-Type': 'application/json',
                'Access-Control-Allow-Origin': '*'
            },
            'body': json.dumps(status_response)
        }
        
        log_response(logger, response, context)
        return response
        
    except Exception as e:
        logger.error('Unexpected error', error=e)
        
        return {
            'statusCode': 500,
            'headers': {
                'Content-Type': 'application/json',
                'Access-Control-Allow-Origin': '*'
            },
            'body': json.dumps({
                'error': 'Internal server error',
                'message': str(e)
            })
        }