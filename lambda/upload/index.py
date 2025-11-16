"""
Upload Lambda Function
Handles video upload initiation and S3 presigned URL generation
"""
import json
import logging
import os
import sys
import uuid
from datetime import datetime, timedelta
from typing import Dict, Any

import boto3
from botocore.exceptions import ClientError

# Add shared directory to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'shared'))
from logger import get_logger, log_request, log_response

# Initialize structured logger
logger = get_logger(__name__)

# Initialize AWS clients
s3_client = boto3.client('s3')
dynamodb = boto3.resource('dynamodb')

# Environment variables
VIDEO_BUCKET = os.environ.get('VIDEO_BUCKET')
DYNAMODB_TABLE = os.environ.get('DYNAMODB_TABLE')
PRESIGNED_URL_EXPIRATION = int(os.environ.get('PRESIGNED_URL_EXPIRATION', '900'))  # 15 minutes

# Validation constants
ALLOWED_CONTENT_TYPES = [
    'video/mp4',
    'video/quicktime',  # MOV
    'video/x-msvideo',  # AVI
    'video/avi',
]
MAX_FILE_SIZE_BYTES = 5 * 1024 * 1024 * 1024  # 5GB


def validate_upload_request(body: Dict[str, Any]) -> tuple[bool, str]:
    """
    Validate upload request parameters
    
    Args:
        body: Request body containing fileName, fileSize, contentType
        
    Returns:
        Tuple of (is_valid, error_message)
    """
    # Check required fields
    required_fields = ['fileName', 'fileSize', 'contentType']
    for field in required_fields:
        if field not in body:
            return False, f"Missing required field: {field}"
    
    # Validate file name
    file_name = body['fileName']
    if not file_name or not isinstance(file_name, str):
        return False, "Invalid fileName: must be a non-empty string"
    
    if len(file_name) > 255:
        return False, "Invalid fileName: exceeds 255 characters"
    
    # Validate file size
    try:
        file_size = int(body['fileSize'])
        if file_size <= 0:
            return False, "Invalid fileSize: must be greater than 0"
        if file_size > MAX_FILE_SIZE_BYTES:
            return False, f"Invalid fileSize: exceeds maximum allowed size of {MAX_FILE_SIZE_BYTES / (1024**3):.1f}GB"
    except (ValueError, TypeError):
        return False, "Invalid fileSize: must be a valid integer"
    
    # Validate content type
    content_type = body['contentType']
    if content_type not in ALLOWED_CONTENT_TYPES:
        return False, f"Invalid contentType: must be one of {', '.join(ALLOWED_CONTENT_TYPES)}"
    
    return True, ""


def generate_presigned_post_url(video_id: str, file_name: str, content_type: str, file_size: int) -> Dict[str, Any]:
    """
    Generate S3 presigned POST URL for direct browser upload
    
    Args:
        video_id: Unique video identifier
        file_name: Original file name
        content_type: MIME type of the file
        file_size: Size of the file in bytes
        
    Returns:
        Dictionary containing upload URL and required fields
    """
    # Create S3 key path with video ID
    s3_key = f"{video_id}/original.mp4"
    
    # Define conditions for the presigned POST
    conditions = [
        {"bucket": VIDEO_BUCKET},
        {"key": s3_key},
        {"Content-Type": content_type},
        ["content-length-range", 1, MAX_FILE_SIZE_BYTES],
    ]
    
    # Define fields to include in the POST
    fields = {
        "Content-Type": content_type,
        "key": s3_key,
    }
    
    try:
        # Generate presigned POST URL
        presigned_post = s3_client.generate_presigned_post(
            Bucket=VIDEO_BUCKET,
            Key=s3_key,
            Fields=fields,
            Conditions=conditions,
            ExpiresIn=PRESIGNED_URL_EXPIRATION
        )
        
        logger.info('Generated presigned POST URL', video_id=video_id, s3_key=s3_key)
        
        return {
            'url': presigned_post['url'],
            'fields': presigned_post['fields'],
            's3Key': s3_key
        }
    except ClientError as e:
        logger.error('Error generating presigned POST URL', error=e, video_id=video_id)
        raise


def initialize_dynamodb_job(video_id: str, file_name: str, file_size: int, content_type: str, s3_key: str) -> None:
    """
    Create initial job record in DynamoDB
    
    Args:
        video_id: Unique video identifier
        file_name: Original file name
        file_size: Size of the file in bytes
        content_type: MIME type of the file
        s3_key: S3 key path for the video
    """
    table = dynamodb.Table(DYNAMODB_TABLE)
    
    current_time = datetime.utcnow().isoformat() + 'Z'
    # TTL set to 30 days from now (matching S3 lifecycle policy)
    ttl = int((datetime.utcnow() + timedelta(days=30)).timestamp())
    
    item = {
        'videoId': video_id,
        'fileName': file_name,
        'fileSize': file_size,
        'contentType': content_type,
        's3Key': s3_key,
        'uploadStatus': 'processing',
        'uploadTimestamp': current_time,
        'analysisStatus': 'pending',
        'extractionStatus': 'pending',
        'synthesisStatus': 'pending',
        'createdAt': current_time,
        'updatedAt': current_time,
        'ttl': ttl
    }
    
    try:
        table.put_item(Item=item)
        logger.info('Initialized DynamoDB job record', video_id=video_id, file_name=file_name)
    except ClientError as e:
        logger.error('Error initializing DynamoDB job', error=e, video_id=video_id)
        raise


def handler(event, context):
    """
    Lambda handler for upload initiation
    
    Expected event structure (API Gateway):
    {
        "body": "{\"fileName\": \"video.mp4\", \"fileSize\": 104857600, \"contentType\": \"video/mp4\"}"
    }
    
    Returns:
    {
        "statusCode": 200,
        "body": "{\"videoId\": \"...\", \"uploadUrl\": \"...\", \"uploadFields\": {...}}"
    }
    """
    log_request(logger, event, context)
    
    try:
        # Parse request body
        if 'body' not in event:
            return {
                'statusCode': 400,
                'headers': {
                    'Content-Type': 'application/json',
                    'Access-Control-Allow-Origin': '*'
                },
                'body': json.dumps({
                    'error': 'Missing request body'
                })
            }
        
        body = json.loads(event['body']) if isinstance(event['body'], str) else event['body']
        
        # Validate request
        is_valid, error_message = validate_upload_request(body)
        if not is_valid:
            logger.warning('Invalid upload request', error_message=error_message, body=body)
            return {
                'statusCode': 400,
                'headers': {
                    'Content-Type': 'application/json',
                    'Access-Control-Allow-Origin': '*'
                },
                'body': json.dumps({
                    'error': error_message
                })
            }
        
        # Generate unique video ID
        video_id = str(uuid.uuid4())
        logger.info('Generated video ID', video_id=video_id, file_name=body['fileName'], file_size=body['fileSize'])
        
        # Generate presigned POST URL
        presigned_data = generate_presigned_post_url(
            video_id=video_id,
            file_name=body['fileName'],
            content_type=body['contentType'],
            file_size=body['fileSize']
        )
        
        # Initialize DynamoDB job record
        initialize_dynamodb_job(
            video_id=video_id,
            file_name=body['fileName'],
            file_size=body['fileSize'],
            content_type=body['contentType'],
            s3_key=presigned_data['s3Key']
        )
        
        # Return success response
        response_body = {
            'videoId': video_id,
            'uploadUrl': presigned_data['url'],
            'uploadFields': presigned_data['fields']
        }
        
        logger.info('Upload initiation successful', video_id=video_id)
        
        response = {
            'statusCode': 200,
            'headers': {
                'Content-Type': 'application/json',
                'Access-Control-Allow-Origin': '*'
            },
            'body': json.dumps(response_body)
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
                'message': 'Failed to initialize upload'
            })
        }
    except json.JSONDecodeError as e:
        logger.error('JSON decode error', error=e)
        return {
            'statusCode': 400,
            'headers': {
                'Content-Type': 'application/json',
                'Access-Control-Allow-Origin': '*'
            },
            'body': json.dumps({
                'error': 'Invalid JSON in request body'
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
