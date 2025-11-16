"""
Synthesize Lambda Function
Handles video synthesis by concatenating segments using AWS MediaConvert
"""
import json
import logging
import os
import sys
import time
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
s3_client = boto3.client('s3')

# Environment variables
VIDEO_BUCKET = os.environ.get('VIDEO_BUCKET')
DYNAMODB_TABLE = os.environ.get('DYNAMODB_TABLE')
MEDIACONVERT_ROLE_ARN = os.environ.get('MEDIACONVERT_ROLE_ARN')
AWS_REGION = os.environ.get('AWS_REGION', 'us-east-1')
# Task 15.3: Read playback URL expiration from environment (1 hour)
PLAYBACK_URL_EXPIRATION = int(os.environ.get('SIGNED_URL_EXPIRATION', '3600'))  # 1 hour

# MediaConvert configuration
JOB_POLL_INTERVAL = 10  # seconds
MAX_RETRIES = 1  # Maximum retry attempts for synthesis

# Initialize MediaConvert client (endpoint will be discovered)
mediaconvert_client = None


def get_mediaconvert_client():
    """
    Get or create MediaConvert client with endpoint discovery
    
    Returns:
        MediaConvert client
    """
    global mediaconvert_client
    
    if mediaconvert_client is None:
        # Discover MediaConvert endpoint
        try:
            mc_client = boto3.client('mediaconvert', region_name=AWS_REGION)
            endpoints = mc_client.describe_endpoints()
            
            if 'Endpoints' in endpoints and len(endpoints['Endpoints']) > 0:
                endpoint_url = endpoints['Endpoints'][0]['Url']
                logger.info(f"MediaConvert endpoint: {endpoint_url}")
                
                # Create client with discovered endpoint
                mediaconvert_client = boto3.client(
                    'mediaconvert',
                    region_name=AWS_REGION,
                    endpoint_url=endpoint_url
                )
            else:
                logger.error("No MediaConvert endpoints found")
                raise Exception("Failed to discover MediaConvert endpoint")
                
        except ClientError as e:
            logger.error(f"Error discovering MediaConvert endpoint: {str(e)}")
            raise
    
    return mediaconvert_client


def get_video_from_dynamodb(video_id: str) -> Optional[Dict[str, Any]]:
    """
    Retrieve video record from DynamoDB
    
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
        
        logger.info(f"Retrieved video record from DynamoDB: video_id={video_id}")
        return response['Item']
        
    except ClientError as e:
        logger.error(f"Error retrieving video from DynamoDB: {str(e)}")
        raise


def update_synthesis_status(video_id: str, status: str, progress: int = None,
                           synthesized_video_key: str = None, 
                           synthesized_video_url: str = None,
                           error: str = None) -> None:
    """
    Update DynamoDB with synthesis status
    
    Args:
        video_id: Unique video identifier
        status: Synthesis status (processing, completed, failed)
        progress: Progress percentage (0-100)
        synthesized_video_key: S3 key for synthesized video
        synthesized_video_url: Signed URL for playback
        error: Error message if synthesis failed
    """
    table = dynamodb.Table(DYNAMODB_TABLE)
    
    current_time = datetime.utcnow().isoformat() + 'Z'
    
    update_expression = "SET synthesisStatus = :status, updatedAt = :updated"
    expression_values = {
        ':status': status,
        ':updated': current_time
    }
    
    if progress is not None:
        update_expression += ", synthesisProgress = :progress"
        expression_values[':progress'] = progress
    
    if synthesized_video_key is not None:
        update_expression += ", synthesizedVideoKey = :key"
        expression_values[':key'] = synthesized_video_key
    
    if synthesized_video_url is not None:
        update_expression += ", synthesizedVideoUrl = :url"
        expression_values[':url'] = synthesized_video_url
    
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
        logger.info(f"Updated synthesis status to '{status}' for video_id={video_id}")
        
    except ClientError as e:
        logger.error(f"Error updating DynamoDB: {str(e)}")
        raise


def create_concatenation_job(video_id: str, segment_keys: List[str], 
                            output_s3_path: str) -> str:
    """
    Create MediaConvert job for concatenating segments
    
    Args:
        video_id: Unique video identifier
        segment_keys: List of S3 keys for segments to concatenate
        output_s3_path: S3 path for output (without filename)
        
    Returns:
        MediaConvert job ID
    """
    mc_client = get_mediaconvert_client()
    
    # Format output filename
    output_filename = "synthesized"
    
    logger.info(f"Creating MediaConvert concatenation job for {len(segment_keys)} segments")
    
    # Build input list with all segments
    inputs = []
    for segment_key in segment_keys:
        input_s3_uri = f"s3://{VIDEO_BUCKET}/{segment_key}"
        inputs.append({
            "FileInput": input_s3_uri,
            "TimecodeSource": "ZEROBASED",
            "AudioSelectors": {
                "Audio Selector 1": {
                    "DefaultSelection": "DEFAULT"
                }
            },
            "VideoSelector": {}
        })
        logger.info(f"Added input: {input_s3_uri}")
    
    # Define job settings for concatenation
    job_settings = {
        "Inputs": inputs,
        "OutputGroups": [
            {
                "Name": "File Group",
                "OutputGroupSettings": {
                    "Type": "FILE_GROUP_SETTINGS",
                    "FileGroupSettings": {
                        "Destination": f"{output_s3_path}{output_filename}"
                    }
                },
                "Outputs": [
                    {
                        "ContainerSettings": {
                            "Container": "MP4",
                            "Mp4Settings": {}
                        },
                        "VideoDescription": {
                            "CodecSettings": {
                                "Codec": "H_264",
                                "H264Settings": {
                                    "RateControlMode": "QVBR",
                                    "MaxBitrate": 5000000,
                                    "QualityTuningLevel": "SINGLE_PASS",
                                    "CodecProfile": "MAIN"
                                }
                            }
                        },
                        "AudioDescriptions": [
                            {
                                "CodecSettings": {
                                    "Codec": "AAC",
                                    "AacSettings": {
                                        "Bitrate": 128000,
                                        "CodingMode": "CODING_MODE_2_0",
                                        "SampleRate": 48000
                                    }
                                }
                            }
                        ]
                    }
                ]
            }
        ]
    }
    
    try:
        response = mc_client.create_job(
            Role=MEDIACONVERT_ROLE_ARN,
            Settings=job_settings,
            UserMetadata={
                'videoId': video_id,
                'segmentCount': str(len(segment_keys)),
                'operation': 'concatenation'
            }
        )
        
        job_id = response['Job']['Id']
        logger.info(f"Created MediaConvert concatenation job {job_id}")
        
        return job_id
        
    except ClientError as e:
        logger.error(f"Error creating MediaConvert job: {str(e)}")
        raise


def monitor_concatenation_job(job_id: str, video_id: str) -> str:
    """
    Monitor MediaConvert concatenation job until completion
    
    Args:
        job_id: MediaConvert job ID to monitor
        video_id: Unique video identifier
        
    Returns:
        Final job status (COMPLETE or ERROR)
    """
    mc_client = get_mediaconvert_client()
    
    job_status = 'SUBMITTED'
    
    while job_status not in ['COMPLETE', 'ERROR', 'CANCELED']:
        time.sleep(JOB_POLL_INTERVAL)
        
        try:
            response = mc_client.get_job(Id=job_id)
            job = response['Job']
            new_status = job['Status']
            
            if new_status != job_status:
                logger.info(f"Job {job_id} status changed: {job_status} -> {new_status}")
                job_status = new_status
            
            # Calculate progress based on job status
            if job_status == 'SUBMITTED':
                progress = 10
            elif job_status == 'PROGRESSING':
                # Get job progress percentage if available
                job_percent = job.get('JobPercentComplete', 50)
                progress = int(10 + (job_percent * 0.9))  # Scale to 10-100%
            elif job_status == 'COMPLETE':
                progress = 100
            else:
                progress = 0
            
            # Update DynamoDB with progress
            update_synthesis_status(video_id, 'processing', progress=progress)
            logger.info(f"Synthesis progress: {progress}%")
            
            if job_status == 'ERROR':
                error_message = job.get('ErrorMessage', 'Unknown error')
                logger.error(f"Job {job_id} failed: {error_message}")
            elif job_status == 'CANCELED':
                logger.warning(f"Job {job_id} was canceled")
            
        except ClientError as e:
            logger.error(f"Error getting job status for {job_id}: {str(e)}")
            return 'ERROR'
    
    return job_status


def generate_signed_url(s3_key: str) -> str:
    """
    Generate signed URL for video playback
    
    Args:
        s3_key: S3 key of the video
        
    Returns:
        Signed URL with 1-hour expiration
    """
    try:
        url = s3_client.generate_presigned_url(
            'get_object',
            Params={
                'Bucket': VIDEO_BUCKET,
                'Key': s3_key
            },
            ExpiresIn=PLAYBACK_URL_EXPIRATION
        )
        
        logger.info(f"Generated signed URL for {s3_key} (expires in {PLAYBACK_URL_EXPIRATION}s)")
        return url
        
    except ClientError as e:
        logger.error(f"Error generating signed URL: {str(e)}")
        raise


def synthesize_video_with_retry(video_id: str, segment_keys: List[str]) -> Optional[str]:
    """
    Synthesize video with retry logic
    
    Args:
        video_id: Unique video identifier
        segment_keys: List of S3 keys for segments
        
    Returns:
        S3 key of synthesized video or None if failed
    """
    output_s3_path = f"s3://{VIDEO_BUCKET}/{video_id}/"
    synthesized_key = f"{video_id}/synthesized.mp4"
    
    for attempt in range(MAX_RETRIES + 1):
        try:
            if attempt > 0:
                logger.info(f"Retry attempt {attempt}/{MAX_RETRIES} for synthesis")
            
            # Create concatenation job
            job_id = create_concatenation_job(
                video_id=video_id,
                segment_keys=segment_keys,
                output_s3_path=output_s3_path
            )
            
            # Monitor job
            job_status = monitor_concatenation_job(job_id, video_id)
            
            if job_status == 'COMPLETE':
                logger.info(f"Synthesis completed successfully for video_id={video_id}")
                return synthesized_key
            else:
                logger.error(f"Synthesis job failed with status: {job_status}")
                
                if attempt < MAX_RETRIES:
                    logger.info(f"Will retry synthesis (attempt {attempt + 1}/{MAX_RETRIES})")
                    time.sleep(5)  # Brief delay before retry
                else:
                    logger.error(f"Max retries exceeded for synthesis")
                    return None
                    
        except Exception as e:
            logger.error(f"Error during synthesis attempt {attempt + 1}: {str(e)}")
            
            if attempt < MAX_RETRIES:
                logger.info(f"Will retry synthesis (attempt {attempt + 1}/{MAX_RETRIES})")
                time.sleep(5)
            else:
                logger.error(f"Max retries exceeded for synthesis")
                return None
    
    return None


def handler(event, context):
    """
    Lambda handler for video synthesis
    
    Expected event structure (from Extract Lambda):
    {
        "videoId": "uuid",
        "segmentKeys": [
            "video-id/segments/segment-000.mp4",
            "video-id/segments/segment-001.mp4"
        ]
    }
    
    Returns:
    {
        "statusCode": 200,
        "body": "{\"videoId\": \"...\", \"status\": \"completed\", \"synthesizedVideoUrl\": \"...\"}"
    }
    """
    log_request(logger, event, context)
    
    video_id = None
    
    try:
        # Parse event (direct invocation from Extract Lambda)
        if 'videoId' not in event:
            raise ValueError("Missing required field: videoId")
        
        if 'segmentKeys' not in event:
            raise ValueError("Missing required field: segmentKeys")
        
        video_id = event['videoId']
        segment_keys = event['segmentKeys']
        
        if not isinstance(segment_keys, list):
            raise ValueError("segmentKeys must be a list")
        
        # Validate minimum segment count (at least 1)
        if len(segment_keys) < 1:
            error_message = "At least 1 segment is required for synthesis"
            logger.error(error_message)
            update_synthesis_status(video_id, 'failed', error=error_message)
            return {
                'statusCode': 400,
                'body': json.dumps({
                    'videoId': video_id,
                    'status': 'failed',
                    'error': error_message
                })
            }
        
        logger.info(f"Processing synthesis for {len(segment_keys)} segments, video_id={video_id}")
        
        # Retrieve video record from DynamoDB to verify it exists
        video_record = get_video_from_dynamodb(video_id)
        if not video_record:
            raise ValueError(f"Video not found: {video_id}")
        
        # Retrieve segment S3 URIs from DynamoDB (already have them in event)
        logger.info(f"Segment keys: {segment_keys}")
        
        # Update status to processing
        update_synthesis_status(video_id, 'processing', progress=0)
        
        # Synthesize video with retry logic
        synthesized_key = synthesize_video_with_retry(video_id, segment_keys)
        
        if synthesized_key:
            # Verify synthesized video was created successfully
            try:
                s3_client.head_object(Bucket=VIDEO_BUCKET, Key=synthesized_key)
                logger.info(f"Verified synthesized video exists: {synthesized_key}")
            except ClientError as e:
                if e.response['Error']['Code'] == '404':
                    error_message = "Synthesized video file not found in S3"
                    logger.error(error_message)
                    update_synthesis_status(video_id, 'failed', error=error_message)
                    return {
                        'statusCode': 500,
                        'body': json.dumps({
                            'videoId': video_id,
                            'status': 'failed',
                            'error': error_message
                        })
                    }
                raise
            
            # Generate signed URL for playback
            signed_url = generate_signed_url(synthesized_key)
            
            # Update status to completed
            update_synthesis_status(
                video_id,
                'completed',
                progress=100,
                synthesized_video_key=synthesized_key,
                synthesized_video_url=signed_url
            )
            
            logger.info(f"Synthesis completed successfully for video_id={video_id}")
            
            return {
                'statusCode': 200,
                'body': json.dumps({
                    'videoId': video_id,
                    'status': 'completed',
                    'message': 'Video synthesis completed successfully',
                    'synthesizedVideoKey': synthesized_key,
                    'synthesizedVideoUrl': signed_url
                })
            }
        else:
            # Synthesis failed after retries
            error_message = "Failed to synthesize video after maximum retries"
            logger.error(error_message)
            
            update_synthesis_status(video_id, 'failed', error=error_message)
            
            return {
                'statusCode': 500,
                'body': json.dumps({
                    'videoId': video_id,
                    'status': 'failed',
                    'error': error_message
                })
            }
        
    except ValueError as e:
        logger.error(f"Validation error: {str(e)}")
        
        if video_id:
            try:
                update_synthesis_status(video_id, 'failed', error=str(e))
            except:
                pass
        
        return {
            'statusCode': 400,
            'body': json.dumps({
                'error': 'Invalid request',
                'message': str(e)
            })
        }
    except ClientError as e:
        logger.error('AWS service error', error=e, video_id=video_id)
        
        if video_id:
            try:
                update_synthesis_status(video_id, 'failed', error=str(e))
            except:
                pass
        
        return {
            'statusCode': 500,
            'body': json.dumps({
                'error': 'Internal server error',
                'message': 'Failed to synthesize video'
            })
        }
    except Exception as e:
        logger.error('Unexpected error', error=e, video_id=video_id)
        
        if video_id:
            try:
                update_synthesis_status(video_id, 'failed', error=str(e))
            except:
                pass
        
        return {
            'statusCode': 500,
            'body': json.dumps({
                'error': 'Internal server error',
                'message': str(e)
            })
        }
