"""
Upload Complete Lambda Function
Handles S3 upload completion events and updates DynamoDB status
"""
import json
import logging
import os
import sys
from datetime import datetime
from typing import Dict, Any
from urllib.parse import unquote_plus

import boto3
from botocore.exceptions import ClientError

# Add shared directory to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'shared'))
from logger import get_logger, log_request, log_response

# Initialize structured logger
logger = get_logger(__name__)

# Initialize AWS clients
dynamodb = boto3.resource('dynamodb')

# Environment variables
DYNAMODB_TABLE = os.environ.get('DYNAMODB_TABLE')


def extract_video_id_from_s3_key(s3_key: str) -> str:
    """
    Extract video ID from S3 key path
    
    Args:
        s3_key: S3 object key (e.g., "video-id/original.mp4")
        
    Returns:
        Video ID extracted from the path
    """
    # S3 key format: {video_id}/original.mp4
    parts = s3_key.split('/')
    if len(parts) >= 2:
        return parts[0]
    
    raise ValueError(f"Invalid S3 key format: {s3_key}")


def update_upload_status(video_id: str, s3_key: str) -> None:
    """
    Update upload status to completed in DynamoDB
    
    Args:
        video_id: Unique video identifier
        s3_key: S3 key path for the uploaded file
    """
    table = dynamodb.Table(DYNAMODB_TABLE)
    
    current_time = datetime.utcnow().isoformat() + 'Z'
    
    try:
        # Update the upload status to completed
        response = table.update_item(
            Key={'videoId': video_id},
            UpdateExpression='SET uploadStatus = :status, updatedAt = :updated, s3Key = :s3key',
            ExpressionAttributeValues={
                ':status': 'completed',
                ':updated': current_time,
                ':s3key': s3_key
            },
            ConditionExpression='attribute_exists(videoId)',
            ReturnValues='UPDATED_NEW'
        )
        
        logger.info('Updated upload status to completed', 
                   video_id=video_id, 
                   s3_key=s3_key,
                   updated_attributes=response.get('Attributes', {}))
        
    except ClientError as e:
        if e.response['Error']['Code'] == 'ConditionalCheckFailedException':
            logger.warning('Video ID not found in DynamoDB', video_id=video_id, s3_key=s3_key)
        else:
            logger.error('Error updating upload status', error=e, video_id=video_id, s3_key=s3_key)
            raise


def handler(event, context):
    """
    Lambda handler for S3 upload completion events
    
    Expected event structure (S3 Event):
    {
        "Records": [
            {
                "eventSource": "aws:s3",
                "eventName": "ObjectCreated:Put",
                "s3": {
                    "bucket": {"name": "bucket-name"},
                    "object": {"key": "video-id/original.mp4"}
                }
            }
        ]
    }
    """
    log_request(logger, event, context)
    
    try:
        # Process each S3 event record
        for record in event.get('Records', []):
            # Verify this is an S3 event
            if record.get('eventSource') != 'aws:s3':
                logger.warning('Skipping non-S3 event', event_source=record.get('eventSource'))
                continue
            
            # Extract S3 information
            s3_info = record.get('s3', {})
            bucket_name = s3_info.get('bucket', {}).get('name')
            s3_key = s3_info.get('object', {}).get('key')
            
            if not s3_key:
                logger.warning('Missing S3 key in event record', record=record)
                continue
            
            # URL decode the S3 key (handles special characters)
            s3_key = unquote_plus(s3_key)
            
            logger.info('Processing S3 upload completion', 
                       bucket=bucket_name, 
                       s3_key=s3_key,
                       event_name=record.get('eventName'))
            
            try:
                # Extract video ID from S3 key
                video_id = extract_video_id_from_s3_key(s3_key)
                
                # Update upload status in DynamoDB
                update_upload_status(video_id, s3_key)
                
                logger.info('Successfully processed upload completion', 
                           video_id=video_id, 
                           s3_key=s3_key)
                
            except ValueError as e:
                logger.error('Invalid S3 key format', error=str(e), s3_key=s3_key)
                continue
            except Exception as e:
                logger.error('Error processing upload completion', 
                           error=e, 
                           s3_key=s3_key)
                # Continue processing other records
                continue
        
        response = {
            'statusCode': 200,
            'body': json.dumps({
                'message': 'Upload completion processed successfully',
                'processed_records': len(event.get('Records', []))
            })
        }
        
        log_response(logger, response, context)
        return response
        
    except Exception as e:
        logger.error('Unexpected error processing S3 events', error=e)
        return {
            'statusCode': 500,
            'body': json.dumps({
                'error': 'Internal server error',
                'message': str(e)
            })
        }