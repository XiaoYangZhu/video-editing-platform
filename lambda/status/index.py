"""
Status Lambda Function
Handles job status queries from DynamoDB
"""
import json
import logging
import os
import sys
from decimal import Decimal
from typing import Dict, Any, Optional

import boto3
from botocore.exceptions import ClientError

# Add shared directory to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'shared'))
from logger import get_logger, log_request, log_response

# Initialize structured logger
logger = get_logger(__name__)

# Initialize AWS clients
dynamodb = boto3.resource('dynamodb')
s3_client = boto3.client('s3')

# Environment variables
VIDEO_BUCKET = os.environ.get('VIDEO_BUCKET')
DYNAMODB_TABLE = os.environ.get('DYNAMODB_TABLE')
SIGNED_URL_EXPIRATION = int(os.environ.get('SIGNED_URL_EXPIRATION', '3600'))  # 1 hour


def convert_decimal(obj):
    """
    Convert DynamoDB Decimal objects to regular Python numbers for JSON serialization
    
    Args:
        obj: Object that may contain Decimal values
        
    Returns:
        Object with Decimal values converted to int or float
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


def get_job_status_from_dynamodb(video_id: str) -> Optional[Dict[str, Any]]:
    """
    Query DynamoDB VideoJobs table for job status
    
    Args:
        video_id: Unique video identifier
        
    Returns:
        Job record or None if not found
    """
    table = dynamodb.Table(DYNAMODB_TABLE)
    
    try:
        response = table.get_item(Key={'videoId': video_id})
        
        if 'Item' not in response:
            logger.warning(f"Job not found in DynamoDB: video_id={video_id}")
            return None
        
        logger.info(f"Retrieved job status from DynamoDB: video_id={video_id}")
        return response['Item']
        
    except ClientError as e:
        logger.error(f"Error retrieving job from DynamoDB: {str(e)}")
        raise


def generate_signed_url(s3_key: str) -> Optional[str]:
    """
    Generate S3 signed URL for video playback
    
    Args:
        s3_key: S3 key path for the video
        
    Returns:
        Signed URL or None if generation fails
    """
    try:
        signed_url = s3_client.generate_presigned_url(
            'get_object',
            Params={
                'Bucket': VIDEO_BUCKET,
                'Key': s3_key
            },
            ExpiresIn=SIGNED_URL_EXPIRATION
        )
        
        logger.info(f"Generated signed URL for s3_key={s3_key}")
        return signed_url
        
    except ClientError as e:
        logger.error(f"Error generating signed URL: {str(e)}")
        return None


def format_status_response(job_record: Dict[str, Any]) -> Dict[str, Any]:
    """
    Format job status response with all relevant fields
    
    Args:
        job_record: DynamoDB job record
        
    Returns:
        Formatted status response with Decimal objects converted
    """
    # Convert all Decimal objects to regular numbers first
    job_record = convert_decimal(job_record)
    
    response = {
        'videoId': job_record.get('videoId'),
        'fileName': job_record.get('fileName'),
        'uploadStatus': job_record.get('uploadStatus', 'pending'),
        'uploadTimestamp': job_record.get('uploadTimestamp'),
        'analysisStatus': job_record.get('analysisStatus', 'pending'),
        'analysisDimension': job_record.get('analysisDimension'),
        'extractionStatus': job_record.get('extractionStatus', 'pending'),
        'extractionProgress': job_record.get('extractionProgress', 0),
        'segmentCount': job_record.get('segmentCount', 0),
        'synthesisStatus': job_record.get('synthesisStatus', 'pending'),
        'synthesisProgress': job_record.get('synthesisProgress', 0),
        'createdAt': job_record.get('createdAt'),
        'updatedAt': job_record.get('updatedAt')
    }
    
    # Include error message if any operation failed
    if 'error' in job_record and job_record['error']:
        response['error'] = job_record['error']
    else:
        response['error'] = None
    
    # Generate signed URL for synthesized video if available
    if job_record.get('synthesisStatus') == 'completed' and job_record.get('synthesizedVideoKey'):
        signed_url = generate_signed_url(job_record['synthesizedVideoKey'])
        response['synthesizedVideoUrl'] = signed_url
    else:
        response['synthesizedVideoUrl'] = None
    
    # Include analysis result if available
    if 'analysisResult' in job_record:
        response['analysisResult'] = convert_decimal(job_record['analysisResult'])
    
    logger.info(f"Formatted status response for video_id={job_record.get('videoId')}")
    return response


def handler(event, context):
    """
    Lambda handler for status queries
    
    Expected event structure (API Gateway):
    {
        "pathParameters": {
            "videoId": "uuid"
        }
    }
    
    Returns:
    {
        "statusCode": 200,
        "body": "{\"videoId\": \"...\", \"uploadStatus\": \"...\", ...}"
    }
    """
    log_request(logger, event, context)
    
    try:
        # Extract videoId from path parameters
        path_parameters = event.get('pathParameters', {})
        
        if not path_parameters or 'videoId' not in path_parameters:
            logger.warning("Missing videoId in path parameters")
            return {
                'statusCode': 400,
                'headers': {
                    'Content-Type': 'application/json',
                    'Access-Control-Allow-Origin': '*'
                },
                'body': json.dumps({
                    'error': 'Missing required path parameter: videoId'
                })
            }
        
        video_id = path_parameters['videoId']
        
        # Validate videoId
        if not video_id or not isinstance(video_id, str):
            logger.warning(f"Invalid videoId: {video_id}")
            return {
                'statusCode': 400,
                'headers': {
                    'Content-Type': 'application/json',
                    'Access-Control-Allow-Origin': '*'
                },
                'body': json.dumps({
                    'error': 'Invalid videoId: must be a non-empty string'
                })
            }
        
        logger.info(f"Querying status for video_id={video_id}")
        
        # Query DynamoDB for job status
        job_record = get_job_status_from_dynamodb(video_id)
        
        if not job_record:
            return {
                'statusCode': 404,
                'headers': {
                    'Content-Type': 'application/json',
                    'Access-Control-Allow-Origin': '*'
                },
                'body': json.dumps({
                    'error': 'Job not found',
                    'videoId': video_id
                })
            }
        
        # Format status response
        status_response = format_status_response(job_record)
        
        logger.info('Status query successful', video_id=video_id)
        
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
        
    except ClientError as e:
        logger.error('AWS service error', error=e)
        return {
            'statusCode': 500,
            'headers': {
                'Content-Type': 'application/json',
                'Access-Control-Allow-Origin': '*'
            },
            'body': json.dumps({
                'error': 'Internal server error',
                'message': 'Failed to retrieve job status'
            })
        }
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
