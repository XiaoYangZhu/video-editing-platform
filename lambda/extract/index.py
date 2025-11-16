"""
Extract Lambda Function
Handles video segment extraction using AWS MediaConvert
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
lambda_client = boto3.client('lambda')

# Environment variables
VIDEO_BUCKET = os.environ.get('VIDEO_BUCKET')
DYNAMODB_TABLE = os.environ.get('DYNAMODB_TABLE')
SYNTHESIZE_LAMBDA_ARN = os.environ.get('SYNTHESIZE_LAMBDA_ARN')
MEDIACONVERT_ROLE_ARN = os.environ.get('MEDIACONVERT_ROLE_ARN')
AWS_REGION = os.environ.get('AWS_REGION', 'us-east-1')

# MediaConvert configuration
MAX_CONCURRENT_JOBS = 10
JOB_POLL_INTERVAL = 10  # seconds
MAX_RETRIES_PER_SEGMENT = 2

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


def update_extraction_status(video_id: str, status: str, progress: int = None,
                            segment_count: int = None, segment_keys: List[str] = None,
                            error: str = None) -> None:
    """
    Update DynamoDB with extraction status
    
    Args:
        video_id: Unique video identifier
        status: Extraction status (processing, completed, failed)
        progress: Progress percentage (0-100)
        segment_count: Number of segments extracted
        segment_keys: List of S3 keys for extracted segments
        error: Error message if extraction failed
    """
    table = dynamodb.Table(DYNAMODB_TABLE)
    
    current_time = datetime.utcnow().isoformat() + 'Z'
    
    update_expression = "SET extractionStatus = :status, updatedAt = :updated"
    expression_values = {
        ':status': status,
        ':updated': current_time
    }
    
    if progress is not None:
        update_expression += ", extractionProgress = :progress"
        expression_values[':progress'] = progress
    
    if segment_count is not None:
        update_expression += ", segmentCount = :count"
        expression_values[':count'] = segment_count
    
    if segment_keys is not None:
        update_expression += ", segmentKeys = :keys"
        expression_values[':keys'] = segment_keys
    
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
        logger.info(f"Updated extraction status to '{status}' for video_id={video_id}")
        
    except ClientError as e:
        logger.error(f"Error updating DynamoDB: {str(e)}")
        raise


def create_mediaconvert_job(video_id: str, segment_index: int, segment: Dict[str, Any],
                           input_s3_uri: str, output_s3_path: str) -> str:
    """
    Create MediaConvert job for a single segment
    
    Args:
        video_id: Unique video identifier
        segment_index: Index of the segment (0-based)
        segment: Segment data with start, end, description
        input_s3_uri: S3 URI of the original video
        output_s3_path: S3 path for output (without filename)
        
    Returns:
        MediaConvert job ID
    """
    mc_client = get_mediaconvert_client()
    
    # Format output filename
    output_filename = f"segment-{segment_index:03d}"
    
    # Convert timestamps to MediaConvert format
    # Parse timestamps which can be in HH:MM:SS, MM:SS, or seconds format
    def parse_timestamp_to_seconds(timestamp_str: str) -> float:
        """Convert timestamp string to seconds"""
        # Handle if already in seconds format (no colons)
        if ':' not in str(timestamp_str):
            try:
                return float(timestamp_str)
            except ValueError:
                raise ValueError(f"Invalid timestamp format: {timestamp_str}")
        
        parts = str(timestamp_str).split(':')
        if len(parts) == 3:
            # HH:MM:SS format
            hours, minutes, seconds = map(int, parts)
            return hours * 3600 + minutes * 60 + seconds
        elif len(parts) == 2:
            # MM:SS format
            minutes, seconds = map(int, parts)
            return minutes * 60 + seconds
        else:
            raise ValueError(f"Invalid timestamp format: {timestamp_str}")
    
    # Convert to seconds for MediaConvert
    start_seconds = parse_timestamp_to_seconds(segment['start'])
    end_seconds = parse_timestamp_to_seconds(segment['end'])
    
    logger.info(f"Creating MediaConvert job for segment {segment_index}: {segment['start']} ({start_seconds}s) - {segment['end']} ({end_seconds}s)")
    
    # Define job settings
    job_settings = {
        "Inputs": [
            {
                "FileInput": input_s3_uri,
                "TimecodeSource": "ZEROBASED",
                "InputClippings": [
                    {
                        "StartTimecode": f"{int(start_seconds // 3600):02d}:{int((start_seconds % 3600) // 60):02d}:{int(start_seconds % 60):02d}:00",
                        "EndTimecode": f"{int(end_seconds // 3600):02d}:{int((end_seconds % 3600) // 60):02d}:{int(end_seconds % 60):02d}:00"
                    }
                ],
                "AudioSelectors": {
                    "Audio Selector 1": {
                        "DefaultSelection": "DEFAULT"
                    }
                },
                "VideoSelector": {}
            }
        ],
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
                        }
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
                'segmentIndex': str(segment_index),
                'description': segment.get('description', '')[:256]  # Limit metadata size
            }
        )
        
        job_id = response['Job']['Id']
        logger.info(f"Created MediaConvert job {job_id} for segment {segment_index}")
        
        return job_id
        
    except ClientError as e:
        logger.error(f"Error creating MediaConvert job: {str(e)}")
        raise


def monitor_mediaconvert_jobs(job_ids: List[str], video_id: str, total_segments: int) -> Dict[str, str]:
    """
    Monitor MediaConvert jobs until completion
    
    Args:
        job_ids: List of MediaConvert job IDs to monitor
        video_id: Unique video identifier
        total_segments: Total number of segments
        
    Returns:
        Dictionary mapping job_id to status (COMPLETE or ERROR)
    """
    mc_client = get_mediaconvert_client()
    
    job_statuses = {job_id: 'SUBMITTED' for job_id in job_ids}
    completed_count = 0
    
    while completed_count < len(job_ids):
        time.sleep(JOB_POLL_INTERVAL)
        
        for job_id in job_ids:
            if job_statuses[job_id] in ['COMPLETE', 'ERROR', 'CANCELED']:
                continue
            
            try:
                response = mc_client.get_job(Id=job_id)
                job = response['Job']
                status = job['Status']
                
                if status != job_statuses[job_id]:
                    logger.info(f"Job {job_id} status changed: {job_statuses[job_id]} -> {status}")
                    job_statuses[job_id] = status
                
                if status in ['COMPLETE', 'ERROR', 'CANCELED']:
                    completed_count += 1
                    
                    if status == 'ERROR':
                        error_message = job.get('ErrorMessage', 'Unknown error')
                        logger.error(f"Job {job_id} failed: {error_message}")
                    elif status == 'CANCELED':
                        logger.warning(f"Job {job_id} was canceled")
                
            except ClientError as e:
                logger.error(f"Error getting job status for {job_id}: {str(e)}")
                job_statuses[job_id] = 'ERROR'
                completed_count += 1
        
        # Calculate and update progress
        progress = int((completed_count / len(job_ids)) * 100)
        update_extraction_status(video_id, 'processing', progress=progress)
        logger.info(f"Extraction progress: {completed_count}/{len(job_ids)} jobs complete ({progress}%)")
    
    return job_statuses


def extract_segments_with_retry(video_id: str, segments: List[Dict[str, Any]],
                                input_s3_uri: str, output_s3_path: str) -> List[str]:
    """
    Extract segments with retry logic for failed jobs
    
    Args:
        video_id: Unique video identifier
        segments: List of segment data
        input_s3_uri: S3 URI of the original video
        output_s3_path: S3 path for output
        
    Returns:
        List of S3 keys for successfully extracted segments
    """
    segment_keys = []
    failed_segments = []
    
    # Track retry attempts for each segment
    retry_counts = {i: 0 for i in range(len(segments))}
    segments_to_process = list(range(len(segments)))
    
    while segments_to_process:
        # Create jobs for segments (up to MAX_CONCURRENT_JOBS at a time)
        batch_size = min(MAX_CONCURRENT_JOBS, len(segments_to_process))
        current_batch = segments_to_process[:batch_size]
        
        logger.info(f"Processing batch of {batch_size} segments: {current_batch}")
        
        job_id_to_segment = {}
        
        for segment_idx in current_batch:
            segment = segments[segment_idx]
            
            try:
                job_id = create_mediaconvert_job(
                    video_id=video_id,
                    segment_index=segment_idx,
                    segment=segment,
                    input_s3_uri=input_s3_uri,
                    output_s3_path=output_s3_path
                )
                job_id_to_segment[job_id] = segment_idx
                
            except Exception as e:
                logger.error(f"Failed to create job for segment {segment_idx}: {str(e)}")
                retry_counts[segment_idx] += 1
                
                if retry_counts[segment_idx] >= MAX_RETRIES_PER_SEGMENT:
                    logger.error(f"Max retries exceeded for segment {segment_idx}")
                    failed_segments.append(segment_idx)
                    segments_to_process.remove(segment_idx)
        
        if not job_id_to_segment:
            # No jobs created in this batch
            break
        
        # Monitor jobs
        job_statuses = monitor_mediaconvert_jobs(
            list(job_id_to_segment.keys()),
            video_id,
            len(segments)
        )
        
        # Process results
        for job_id, status in job_statuses.items():
            segment_idx = job_id_to_segment[job_id]
            
            if status == 'COMPLETE':
                # Add segment key to list
                segment_key = f"{video_id}/segments/segment-{segment_idx:03d}.mp4"
                segment_keys.append(segment_key)
                segments_to_process.remove(segment_idx)
                logger.info(f"Segment {segment_idx} extracted successfully: {segment_key}")
                
            else:
                # Job failed, retry if under limit
                retry_counts[segment_idx] += 1
                
                if retry_counts[segment_idx] >= MAX_RETRIES_PER_SEGMENT:
                    logger.error(f"Max retries exceeded for segment {segment_idx}")
                    failed_segments.append(segment_idx)
                    segments_to_process.remove(segment_idx)
                else:
                    logger.warning(f"Retrying segment {segment_idx} (attempt {retry_counts[segment_idx] + 1})")
    
    if failed_segments:
        logger.error(f"Failed to extract {len(failed_segments)} segments: {failed_segments}")
    
    return segment_keys


def invoke_synthesize_lambda(video_id: str, segment_keys: List[str]) -> None:
    """
    Asynchronously invoke Synthesize Lambda function
    
    Args:
        video_id: Unique video identifier
        segment_keys: List of S3 keys for extracted segments
    """
    payload = {
        'videoId': video_id,
        'segmentKeys': segment_keys
    }
    
    try:
        response = lambda_client.invoke(
            FunctionName=SYNTHESIZE_LAMBDA_ARN,
            InvocationType='Event',  # Asynchronous invocation
            Payload=json.dumps(payload)
        )
        
        logger.info(f"Invoked Synthesize Lambda asynchronously for video_id={video_id}")
        logger.info(f"Lambda invocation response status: {response['StatusCode']}")
        
    except ClientError as e:
        logger.error(f"Error invoking Synthesize Lambda: {str(e)}")
        raise


def handler(event, context):
    """
    Lambda handler for segment extraction
    
    Expected event structure (from Analysis Lambda):
    {
        "videoId": "uuid",
        "segments": [
            {
                "start": "00:01:23",
                "end": "00:01:45",
                "description": "Goal scored by player #10"
            }
        ]
    }
    
    Returns:
    {
        "statusCode": 200,
        "body": "{\"videoId\": \"...\", \"status\": \"completed\", \"segmentCount\": 3}"
    }
    """
    log_request(logger, event, context)
    
    video_id = None
    
    try:
        # Parse event (direct invocation from Analysis Lambda)
        if 'videoId' not in event:
            raise ValueError("Missing required field: videoId")
        
        if 'segments' not in event:
            raise ValueError("Missing required field: segments")
        
        video_id = event['videoId']
        segments = event['segments']
        
        if not isinstance(segments, list):
            raise ValueError("segments must be a list")
        
        if len(segments) == 0:
            logger.warning(f"No segments to extract for video_id={video_id}")
            update_extraction_status(video_id, 'completed', progress=100, segment_count=0, segment_keys=[])
            return {
                'statusCode': 200,
                'body': json.dumps({
                    'videoId': video_id,
                    'status': 'completed',
                    'message': 'No segments to extract',
                    'segmentCount': 0
                })
            }
        
        # Filter segments to only include those within the first 2 minutes (120 seconds)
        # This avoids processing hallucinated timestamps beyond video duration
        MAX_TIMESTAMP_SECONDS = 120  # 2 minutes
        original_segment_count = len(segments)
        
        filtered_segments = []
        for segment in segments:
            try:
                start_time = segment.get('start', '0')
                # Handle both string and numeric formats
                if isinstance(start_time, str):
                    # If it contains ':', it's in MM:SS format, otherwise it's seconds
                    if ':' in start_time:
                        parts = start_time.split(':')
                        if len(parts) == 2:
                            start_seconds = int(parts[0]) * 60 + int(parts[1])
                        else:
                            start_seconds = int(start_time)
                    else:
                        start_seconds = int(start_time)
                else:
                    start_seconds = int(start_time)
                
                # Only include segments that start within the first 2 minutes
                if start_seconds < MAX_TIMESTAMP_SECONDS:
                    filtered_segments.append(segment)
                else:
                    logger.info(f"Skipping segment starting at {start_seconds}s (beyond {MAX_TIMESTAMP_SECONDS}s limit)")
            except (ValueError, TypeError) as e:
                logger.warning(f"Error parsing segment timestamp: {e}, skipping segment")
                continue
        
        segments = filtered_segments
        
        if len(segments) < original_segment_count:
            logger.warning(f"Filtered segments: {original_segment_count} -> {len(segments)} (keeping only segments within first {MAX_TIMESTAMP_SECONDS}s)")
        
        logger.info(f"Processing {len(segments)} segments for video_id={video_id}")
        
        # Retrieve video record from DynamoDB
        video_record = get_video_from_dynamodb(video_id)
        if not video_record:
            raise ValueError(f"Video not found: {video_id}")
        
        # Get original video S3 URI
        s3_key = video_record.get('s3Key')
        if not s3_key:
            raise ValueError(f"Video S3 key not found for video_id={video_id}")
        
        input_s3_uri = f"s3://{VIDEO_BUCKET}/{s3_key}"
        logger.info(f"Input video S3 URI: {input_s3_uri}")
        
        # Create subdirectory path for segments
        output_s3_path = f"s3://{VIDEO_BUCKET}/{video_id}/segments/"
        logger.info(f"Output S3 path: {output_s3_path}")
        
        # Update status to processing
        update_extraction_status(video_id, 'processing', progress=0)
        
        # Extract segments with retry logic
        segment_keys = extract_segments_with_retry(
            video_id=video_id,
            segments=segments,
            input_s3_uri=input_s3_uri,
            output_s3_path=output_s3_path
        )
        
        # Verify all segments extracted successfully
        if len(segment_keys) == len(segments):
            logger.info(f"All {len(segment_keys)} segments extracted successfully")
            
            # Update status to completed
            update_extraction_status(
                video_id,
                'completed',
                progress=100,
                segment_count=len(segment_keys),
                segment_keys=segment_keys
            )
            
            # Invoke Synthesize Lambda
            invoke_synthesize_lambda(video_id, segment_keys)
            
            return {
                'statusCode': 200,
                'body': json.dumps({
                    'videoId': video_id,
                    'status': 'completed',
                    'message': 'All segments extracted successfully, synthesis started',
                    'segmentCount': len(segment_keys)
                })
            }
        else:
            # Some segments failed
            failed_count = len(segments) - len(segment_keys)
            error_message = f"Failed to extract {failed_count} out of {len(segments)} segments"
            logger.error(error_message)
            
            update_extraction_status(
                video_id,
                'failed',
                progress=int((len(segment_keys) / len(segments)) * 100),
                segment_count=len(segment_keys),
                segment_keys=segment_keys,
                error=error_message
            )
            
            return {
                'statusCode': 500,
                'body': json.dumps({
                    'videoId': video_id,
                    'status': 'failed',
                    'error': error_message,
                    'segmentCount': len(segment_keys),
                    'expectedCount': len(segments)
                })
            }
        
    except ValueError as e:
        logger.error(f"Validation error: {str(e)}")
        
        if video_id:
            try:
                update_extraction_status(video_id, 'failed', error=str(e))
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
                update_extraction_status(video_id, 'failed', error=str(e))
            except:
                pass
        
        return {
            'statusCode': 500,
            'body': json.dumps({
                'error': 'Internal server error',
                'message': 'Failed to extract segments'
            })
        }
    except Exception as e:
        logger.error('Unexpected error', error=e, video_id=video_id)
        
        if video_id:
            try:
                update_extraction_status(video_id, 'failed', error=str(e))
            except:
                pass
        
        return {
            'statusCode': 500,
            'body': json.dumps({
                'error': 'Internal server error',
                'message': str(e)
            })
        }
