"""
Analysis Lambda Function
Handles video analysis using Amazon Bedrock Nova Pro with async/polling pattern
"""
import json
import logging
import os
import sys
import time
import re
import tempfile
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

# Configure Bedrock client with extended timeout for video analysis
from botocore.config import Config
bedrock_config = Config(
    read_timeout=600,  # 10 minutes for video analysis
    connect_timeout=10,
    retries={'max_attempts': 3}
)
bedrock_runtime = boto3.client('bedrock-runtime', region_name='us-west-2', config=bedrock_config)
lambda_client = boto3.client('lambda')

# Environment variables
VIDEO_BUCKET = os.environ.get('VIDEO_BUCKET')
DYNAMODB_TABLE = os.environ.get('DYNAMODB_TABLE')
EXTRACT_LAMBDA_ARN = os.environ.get('EXTRACT_LAMBDA_ARN')

# Bedrock configuration
BEDROCK_MODEL_ID = 'us.amazon.nova-pro-v1:0'
BEDROCK_TIMEOUT = 300  # 5 minutes
BEDROCK_MAX_TOKENS = 8192  # Increased to handle larger responses

# Retry configuration for throttling
MAX_RETRIES = 5
INITIAL_BACKOFF = 1  # seconds


def validate_analysis_request(body: Dict[str, Any]) -> tuple[bool, str]:
    """
    Validate analysis request parameters
    
    Args:
        body: Request body containing videoId and analysisDimension
        
    Returns:
        Tuple of (is_valid, error_message)
    """
    # Check required fields
    if 'videoId' not in body:
        return False, "Missing required field: videoId"
    
    if 'analysisDimension' not in body:
        return False, "Missing required field: analysisDimension"
    
    # Validate videoId
    video_id = body['videoId']
    if not video_id or not isinstance(video_id, str):
        return False, "Invalid videoId: must be a non-empty string"
    
    # Validate analysisDimension
    analysis_dimension = body['analysisDimension']
    if not analysis_dimension or not isinstance(analysis_dimension, str):
        return False, "Invalid analysisDimension: must be a non-empty string"
    
    if len(analysis_dimension) > 1000:
        return False, "Invalid analysisDimension: exceeds 1000 characters"
    
    return True, ""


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


def update_analysis_status(video_id: str, status: str, analysis_dimension: str = None, 
                          analysis_result: List[Dict] = None, error: str = None) -> None:
    """
    Update DynamoDB with analysis status
    
    Args:
        video_id: Unique video identifier
        status: Analysis status (processing, completed, failed)
        analysis_dimension: User-specified analysis criteria
        analysis_result: Parsed segments from Bedrock
        error: Error message if analysis failed
    """
    table = dynamodb.Table(DYNAMODB_TABLE)
    
    current_time = datetime.utcnow().isoformat() + 'Z'
    
    update_expression = "SET analysisStatus = :status, updatedAt = :updated"
    expression_values = {
        ':status': status,
        ':updated': current_time
    }
    
    if analysis_dimension is not None:
        update_expression += ", analysisDimension = :dimension"
        expression_values[':dimension'] = analysis_dimension
    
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


def invoke_bedrock_with_retry(s3_uri: str, analysis_dimension: str, video_duration: Optional[float] = None) -> Dict[str, Any]:
    """
    Invoke Bedrock Nova Pro with exponential backoff for throttling
    
    Args:
        s3_uri: S3 URI of the video
        analysis_dimension: User-specified analysis criteria
        video_duration: Optional video duration in seconds (helps reduce hallucinations)
        
    Returns:
        Bedrock response
    """
    # Construct prompt with optional duration context
    if video_duration:
        # Convert duration to MM:SS format for clarity
        minutes = int(video_duration // 60)
        seconds = int(video_duration % 60)
        duration_str = f"{minutes:02d}:{seconds:02d}"
        
        prompt = f"""Analyze this video and identify key moments matching: {analysis_dimension}

IMPORTANT VIDEO CONTEXT:
- This video is {int(video_duration)} seconds long (duration: {duration_str})
- The video starts at 00:00 and ends at {duration_str}
- Do NOT generate timestamps beyond {duration_str}
- Only identify segments that exist within the actual video duration

Return your response as a JSON array with the following format:
[
  {{
    "start": "MM:SS",
    "end": "MM:SS",
    "description": "Brief description of the segment"
  }}
]

CRITICAL INSTRUCTIONS:
- Identify more than two related key moments that match the criteria
- Each segment should be approximately 5 SECONDS long
- Capture distinct moments or actions that match the criteria
- Timestamps MUST be in MM:SS format where MM=minutes, SS=seconds
- Example: "01:23" means 1 minute and 23 seconds into the video
- Example: "00:45" means 45 seconds into the video
- Timestamps start from 00:00 at the beginning of the video
- ALL timestamps must be between 00:00 and {duration_str}
- Do NOT use hours in the timestamp (use MM:SS even for videos over 1 hour)
- Ensure start time is before end time
- Each segment should be approximately 5 seconds long (e.g., 00:10 to 00:15)
- Only include segments that clearly match the criteria
- If no segments match, return an empty array []
- Return ONLY the JSON array, no additional text"""
    else:
        # Fallback prompt without duration (original version)
        prompt = f"""Analyze this video and identify key moments matching: {analysis_dimension}

Return your response as a JSON array with the following format:
[
  {{
    "start": "MM:SS",
    "end": "MM:SS",
    "description": "Brief description of the segment"
  }}
]

CRITICAL INSTRUCTIONS:
- Identify more than two related key moments that match the criteria
- Each segment should be approximately 5 SECONDS long
- Capture distinct moments or actions that match the criteria
- Timestamps MUST be in MM:SS format where MM=minutes, SS=seconds
- Example: "01:23" means 1 minute and 23 seconds into the video
- Example: "00:45" means 45 seconds into the video
- Timestamps start from 00:00 at the beginning of the video
- Do NOT use hours in the timestamp (use MM:SS even for videos over 1 hour)
- Ensure start time is before end time
- Each segment should be approximately 5 seconds long (e.g., 00:10 to 00:15)
- Only include segments that clearly match the criteria
- If no segments match, return an empty array []
- Return ONLY the JSON array, no additional text"""

    # Prepare request body
    request_body = {
        "messages": [
            {
                "role": "user",
                "content": [
                    {
                        "video": {
                            "format": "mp4",
                            "source": {
                                "s3Location": {
                                    "uri": s3_uri
                                }
                            }
                        }
                    },
                    {
                        "text": prompt
                    }
                ]
            }
        ],
        "inferenceConfig": {
            "maxTokens": BEDROCK_MAX_TOKENS,
            "temperature": 0.3,
            "topP": 0.9
        }
    }
    
    # Retry loop with exponential backoff
    for attempt in range(MAX_RETRIES):
        try:
            logger.info(f"Invoking Bedrock Nova Pro (attempt {attempt + 1}/{MAX_RETRIES})")
            
            response = bedrock_runtime.converse(
                modelId=BEDROCK_MODEL_ID,
                messages=request_body['messages'],
                inferenceConfig=request_body['inferenceConfig']
            )
            
            logger.info(f"Bedrock invocation successful")
            return response
            
        except ClientError as e:
            error_code = e.response.get('Error', {}).get('Code', '')
            
            # Handle throttling with exponential backoff
            if error_code in ['ThrottlingException', 'TooManyRequestsException']:
                if attempt < MAX_RETRIES - 1:
                    backoff_time = INITIAL_BACKOFF * (2 ** attempt)
                    logger.warning(f"Throttled by Bedrock, retrying in {backoff_time}s...")
                    time.sleep(backoff_time)
                    continue
                else:
                    logger.error(f"Max retries exceeded for throttling")
                    raise
            else:
                # Non-throttling error, don't retry
                logger.error(f"Bedrock error: {str(e)}")
                raise
        except Exception as e:
            logger.error(f"Unexpected error invoking Bedrock: {str(e)}")
            raise
    
    raise Exception("Failed to invoke Bedrock after maximum retries")


def parse_timestamp(timestamp_str: str) -> Optional[str]:
    """
    Parse and validate timestamp format, convert to seconds
    
    Args:
        timestamp_str: Timestamp string in MM:SS or HH:MM:SS format
        
    Returns:
        Timestamp in seconds as string, or None if invalid
    """
    timestamp_str = str(timestamp_str).strip()
    
    # Try MM:SS format first (most common from Bedrock)
    pattern_mmss = r'^(\d{1,2}):(\d{2})$'
    match = re.match(pattern_mmss, timestamp_str)
    
    if match:
        minutes, seconds = match.groups()
        minutes = int(minutes)
        seconds = int(seconds)
        
        if seconds >= 60:
            logger.warning(f"Invalid seconds in timestamp {timestamp_str}: {seconds} >= 60")
            return None
        
        total_seconds = minutes * 60 + seconds
        logger.debug(f"Parsed MM:SS timestamp {timestamp_str} -> {total_seconds} seconds")
        return str(total_seconds)
    
    # Try HH:MM:SS format
    pattern_hhmmss = r'^(\d{1,2}):(\d{2}):(\d{2})$'
    match = re.match(pattern_hhmmss, timestamp_str)
    
    if match:
        hours, minutes, seconds = match.groups()
        hours = int(hours)
        minutes = int(minutes)
        seconds = int(seconds)
        
        if minutes >= 60 or seconds >= 60:
            logger.warning(f"Invalid time components in timestamp {timestamp_str}")
            return None
        
        total_seconds = hours * 3600 + minutes * 60 + seconds
        logger.debug(f"Parsed HH:MM:SS timestamp {timestamp_str} -> {total_seconds} seconds")
        return str(total_seconds)
    
    logger.warning(f"Could not parse timestamp format: {timestamp_str}")
    return None


def parse_bedrock_response(response: Dict[str, Any]) -> List[Dict[str, Any]]:
    """
    Parse and validate Bedrock Nova Pro response
    
    Args:
        response: Raw Bedrock response
        
    Returns:
        List of validated segments with start, end, description
    """
    try:
        # Extract content from response
        output = response.get('output', {})
        message = output.get('message', {})
        content_blocks = message.get('content', [])
        
        if not content_blocks:
            logger.warning("No content in Bedrock response")
            return []
        
        # Get text content
        text_content = None
        for block in content_blocks:
            if 'text' in block:
                text_content = block['text']
                break
        
        if not text_content:
            logger.warning("No text content in Bedrock response")
            return []
        
        logger.info(f"Bedrock response text: {text_content}")
        
        # Parse JSON from text
        # Handle potential markdown code blocks
        text_content = text_content.strip()
        if text_content.startswith('```'):
            # Remove markdown code block markers
            lines = text_content.split('\n')
            text_content = '\n'.join(lines[1:-1]) if len(lines) > 2 else text_content
        
        try:
            segments_data = json.loads(text_content)
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse JSON from Bedrock response: {str(e)}")
            logger.error(f"Response length: {len(text_content)} characters")
            logger.error(f"Response preview (first 500 chars): {text_content[:500]}")
            logger.error(f"Response preview (last 500 chars): {text_content[-500:]}")
            
            # Try to extract partial JSON if response was truncated
            # Look for the last complete segment before truncation
            try:
                # Find the last complete closing brace
                last_complete = text_content.rfind('}')
                if last_complete > 0:
                    # Try to close the array
                    partial_json = text_content[:last_complete + 1] + ']'
                    segments_data = json.loads(partial_json)
                    logger.warning(f"Recovered {len(segments_data)} segments from truncated response")
                else:
                    return []
            except Exception as recovery_error:
                logger.error(f"Failed to recover partial segments: {str(recovery_error)}")
                return []
        
        if not isinstance(segments_data, list):
            logger.error("Bedrock response is not a JSON array")
            return []
        
        # Validate and parse each segment
        validated_segments = []
        for idx, segment in enumerate(segments_data):
            if not isinstance(segment, dict):
                logger.warning(f"Segment {idx} is not a dictionary, skipping")
                continue
            
            # Validate required fields
            if 'start' not in segment or 'end' not in segment:
                logger.warning(f"Segment {idx} missing start or end timestamp, skipping")
                continue
            
            # Parse and validate timestamps (convert to seconds)
            start_seconds = parse_timestamp(str(segment['start']))
            end_seconds = parse_timestamp(str(segment['end']))
            
            if not start_seconds or not end_seconds:
                logger.warning(f"Segment {idx} has invalid timestamp format, skipping")
                continue
            
            # Ensure start is before end
            if int(start_seconds) >= int(end_seconds):
                logger.warning(f"Segment {idx} has start >= end, skipping")
                continue
            
            # Add validated segment with timestamps in seconds
            validated_segment = {
                'start': start_seconds,
                'end': end_seconds,
                'description': segment.get('description', '')
            }
            validated_segments.append(validated_segment)
            logger.info(f"Validated segment {idx}: {validated_segment}")
        
        logger.info(f"Parsed {len(validated_segments)} valid segments from Bedrock response")
        return validated_segments
        
    except json.JSONDecodeError as e:
        logger.error(f"Failed to parse JSON from Bedrock response: {str(e)}")
        return []
    except Exception as e:
        logger.error(f"Error parsing Bedrock response: {str(e)}")
        return []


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


def parse_mp4_duration(file_path: str) -> Optional[float]:
    """
    Parse MP4 file to extract duration from mvhd atom
    
    Args:
        file_path: Path to MP4 file
        
    Returns:
        Duration in seconds, or None if not found
    """
    try:
        with open(file_path, 'rb') as f:
            # Read first 8MB to find moov atom (should be enough for most videos)
            data = f.read(8 * 1024 * 1024)
            
            # Find moov atom
            moov_pos = data.find(b'moov')
            if moov_pos == -1:
                logger.warning("Could not find moov atom in MP4 file")
                return None
            
            # Find mvhd atom within moov
            mvhd_pos = data.find(b'mvhd', moov_pos)
            if mvhd_pos == -1:
                logger.warning("Could not find mvhd atom in MP4 file")
                return None
            
            # mvhd structure: 4 bytes size + 4 bytes 'mvhd' + version/flags + creation/modification time + timescale + duration
            # Skip to timescale (offset 12 from mvhd start for version 0)
            mvhd_data_start = mvhd_pos + 4  # Skip 'mvhd' string
            version = data[mvhd_data_start]
            
            if version == 0:
                # Version 0: 32-bit values
                timescale_offset = mvhd_data_start + 12
                duration_offset = mvhd_data_start + 16
                
                timescale = int.from_bytes(data[timescale_offset:timescale_offset+4], 'big')
                duration_units = int.from_bytes(data[duration_offset:duration_offset+4], 'big')
            else:
                # Version 1: 64-bit values
                timescale_offset = mvhd_data_start + 20
                duration_offset = mvhd_data_start + 24
                
                timescale = int.from_bytes(data[timescale_offset:timescale_offset+4], 'big')
                duration_units = int.from_bytes(data[duration_offset:duration_offset+8], 'big')
            
            if timescale > 0:
                duration_seconds = duration_units / timescale
                logger.info(f"Parsed MP4 duration: {duration_seconds}s (timescale={timescale}, units={duration_units})")
                return duration_seconds
            else:
                logger.warning(f"Invalid timescale: {timescale}")
                return None
                
    except Exception as e:
        logger.error(f"Error parsing MP4 duration: {str(e)}")
        return None


def get_video_duration_from_s3(s3_uri: str) -> Optional[float]:
    """
    Get video duration by downloading video and parsing MP4 metadata
    
    Args:
        s3_uri: S3 URI of the video
        
    Returns:
        Duration in seconds, or None if not available
    """
    try:
        # Parse S3 URI
        if not s3_uri.startswith('s3://'):
            return None
        
        parts = s3_uri[5:].split('/', 1)
        bucket = parts[0]
        key = parts[1] if len(parts) > 1 else ''
        
        # First, check S3 metadata for duration
        response = s3_client.head_object(Bucket=bucket, Key=key)
        metadata = response.get('Metadata', {})
        if 'duration' in metadata:
            duration = float(metadata['duration'])
            logger.info(f"Found video duration in S3 metadata: {duration}s")
            return duration
        
        # If not in metadata, download video and parse MP4 structure
        logger.info(f"Duration not in S3 metadata, downloading video to parse MP4 metadata")
        
        # Create temporary file
        with tempfile.NamedTemporaryFile(suffix='.mp4', delete=False) as tmp_file:
            tmp_path = tmp_file.name
            
            try:
                # Download video from S3
                logger.info(f"Downloading video from S3: {s3_uri}")
                s3_client.download_file(bucket, key, tmp_path)
                
                # Parse MP4 to get duration
                duration = parse_mp4_duration(tmp_path)
                
                if duration:
                    logger.info(f"Video duration from MP4 parsing: {duration}s")
                    
                    # Save duration to S3 metadata for future use
                    try:
                        s3_client.copy_object(
                            Bucket=bucket,
                            Key=key,
                            CopySource={'Bucket': bucket, 'Key': key},
                            Metadata={'duration': str(duration)},
                            MetadataDirective='REPLACE'
                        )
                        logger.info(f"Saved duration to S3 metadata")
                    except Exception as meta_error:
                        logger.warning(f"Failed to save duration to S3 metadata: {str(meta_error)}")
                    
                    return duration
                else:
                    logger.error(f"Failed to parse MP4 duration")
                    return None
                    
            finally:
                # Clean up temporary file
                if os.path.exists(tmp_path):
                    os.remove(tmp_path)
        
    except Exception as e:
        logger.error(f"Error getting video duration: {str(e)}")
        return None


def filter_segments_by_duration(segments: List[Dict[str, Any]], max_duration: Optional[float] = None) -> List[Dict[str, Any]]:
    """
    Filter out segments that exceed video duration
    
    CRITICAL: This function prevents Nova hallucinated timestamps from being saved to database.
    Only segments within the actual video duration will be kept.
    
    Args:
        segments: List of segments with start/end in seconds
        max_duration: Maximum video duration in seconds (if known)
        
    Returns:
        Filtered list of valid segments within video duration
    """
    if not segments:
        return segments
    
    # CRITICAL: If we don't know the duration, use a conservative limit
    # Nova often hallucinates timestamps beyond actual video duration
    if max_duration is None:
        # Use conservative 5-minute (300 seconds) limit for videos
        # This prevents accepting extremely long hallucinated timestamps while allowing longer videos
        max_duration = 300.0  # 5 minutes
        logger.warning(
            f"Video duration unknown, using conservative 5-minute (300s) limit. "
            f"Segments beyond this will be filtered out to prevent Nova hallucinations."
        )
    else:
        logger.info(f"Using actual video duration for filtering: {max_duration}s")
    
    filtered_segments = []
    skipped_count = 0
    
    for segment in segments:
        start = int(segment['start'])
        end = int(segment['end'])
        
        # STRICT FILTERING: Skip segments that start at or beyond video duration
        if start >= max_duration:
            logger.warning(
                f"FILTERED OUT segment {start}-{end}s: starts at/beyond video duration ({max_duration}s). "
                f"This is likely a Nova hallucination."
            )
            skipped_count += 1
            continue
        
        # STRICT FILTERING: Skip segments that end beyond video duration
        # Do NOT trim - completely reject segments that go beyond duration
        if end > max_duration:
            logger.warning(
                f"FILTERED OUT segment {start}-{end}s: ends beyond video duration ({max_duration}s). "
                f"This is likely a Nova hallucination."
            )
            skipped_count += 1
            continue
        
        # Validate segment is at least 1 second long
        if end - start < 1:
            logger.warning(f"FILTERED OUT segment {start}-{end}s: too short (< 1 second)")
            skipped_count += 1
            continue
        
        # Segment is valid - keep it
        filtered_segments.append(segment)
    
    logger.info(
        f"Segment filtering complete: {len(segments)} total -> {len(filtered_segments)} valid, "
        f"{skipped_count} filtered out (beyond duration or invalid)"
    )
    
    if skipped_count > 0:
        logger.warning(
            f"⚠️  {skipped_count} segments were filtered out because they exceeded video duration. "
            f"These will NOT be saved to database."
        )
    
    return filtered_segments


def process_video_in_background(video_id: str, analysis_dimension: str, s3_uri: str):
    """
    Background processing function - runs Bedrock analysis
    This is called asynchronously and takes several minutes
    
    Args:
        video_id: Video ID
        analysis_dimension: Analysis criteria
        s3_uri: S3 URI of video
    """
    try:
        logger.info(f"Background processing started for video_id={video_id}")
        
        # Get video duration BEFORE invoking Bedrock
        # This helps reduce hallucinations by providing duration context in the prompt
        video_duration = get_video_duration_from_s3(s3_uri)
        if video_duration:
            logger.info(f"Video duration detected: {video_duration}s - will include in prompt to reduce hallucinations")
        else:
            logger.warning(f"Could not detect video duration - proceeding without duration context in prompt")
        
        # Invoke Bedrock synchronously (this takes several minutes)
        # Pass video_duration to help Nova avoid generating timestamps beyond video length
        bedrock_response = invoke_bedrock_with_retry(s3_uri, analysis_dimension, video_duration)
        
        # Parse response
        segments = parse_bedrock_response(bedrock_response)
        
        # Filter segments by video duration to remove hallucinated timestamps
        segments = filter_segments_by_duration(segments, video_duration)
        
        # Update DB with results
        update_analysis_status(
            video_id,
            'completed',
            analysis_result=segments
        )
        
        # If segments found, trigger extraction
        if segments:
            invoke_extract_lambda(video_id, segments)
        
        logger.info(f"Background processing completed with {len(segments)} segments for video_id={video_id}")
        
    except Exception as e:
        logger.error(f"Background processing failed for video_id={video_id}: {str(e)}")
        update_analysis_status(video_id, 'failed', error=str(e))
        raise


def handler(event, context):
    """
    Lambda handler for video analysis with async/polling pattern
    
    Flow:
    1. Initial request: Start background processing, return 202 with "processing" status
    2. Polling requests: Check DB status, return current state
    3. Background invocation: Actually run Bedrock analysis (takes minutes)
    
    Expected event structure (API Gateway):
    {
        "body": "{\"videoId\": \"uuid\", \"analysisDimension\": \"Extract all goal-scoring segments\"}"
    }
    
    Background invocation event:
    {
        "background": true,
        "videoId": "uuid",
        "analysisDimension": "...",
        "s3Uri": "s3://..."
    }
    
    Returns:
    {
        "statusCode": 200|202,
        "body": "{\"videoId\": \"...\", \"status\": \"processing|completed\", \"analysisResult\": [...]}"
    }
    """
    log_request(logger, event, context)
    
    try:
        # Check if this is a background invocation
        if event.get('background') == True:
            video_id = event['videoId']
            analysis_dimension = event['analysisDimension']
            s3_uri = event['s3Uri']
            
            logger.info(f"Background invocation detected for video_id={video_id}")
            process_video_in_background(video_id, analysis_dimension, s3_uri)
            
            return {'statusCode': 200, 'body': 'Background processing complete'}
        
        # Parse request body (API Gateway request)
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
        is_valid, error_message = validate_analysis_request(body)
        if not is_valid:
            logger.warning(f"Invalid analysis request: {error_message}")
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
        
        video_id = body['videoId']
        analysis_dimension = body['analysisDimension']
        
        # Retrieve video from DynamoDB
        video_record = get_video_from_dynamodb(video_id)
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
        
        # Check if video upload is complete
        if video_record.get('uploadStatus') != 'completed':
            return {
                'statusCode': 400,
                'headers': {
                    'Content-Type': 'application/json',
                    'Access-Control-Allow-Origin': '*'
                },
                'body': json.dumps({
                    'error': 'Video upload not completed',
                    'videoId': video_id,
                    'uploadStatus': video_record.get('uploadStatus')
                })
            }
        
        # Check current analysis status
        current_analysis_status = video_record.get('analysisStatus')
        
        # If already completed, return results immediately
        if current_analysis_status == 'completed':
            logger.info(f"Analysis already completed for video_id={video_id}")
            return {
                'statusCode': 200,
                'headers': {
                    'Content-Type': 'application/json',
                    'Access-Control-Allow-Origin': '*'
                },
                'body': json.dumps({
                    'videoId': video_id,
                    'status': 'completed',
                    'analysisResult': video_record.get('analysisResult', []),
                    'analysisDimension': video_record.get('analysisDimension')
                })
            }
        
        # If processing, return current status (polling response)
        if current_analysis_status == 'processing':
            logger.info(f"Analysis still processing for video_id={video_id}")
            return {
                'statusCode': 202,
                'headers': {
                    'Content-Type': 'application/json',
                    'Access-Control-Allow-Origin': '*'
                },
                'body': json.dumps({
                    'videoId': video_id,
                    'status': 'processing',
                    'message': 'Analysis in progress'
                })
            }
        
        # If failed, return error
        if current_analysis_status == 'failed':
            logger.info(f"Analysis failed for video_id={video_id}")
            return {
                'statusCode': 500,
                'headers': {
                    'Content-Type': 'application/json',
                    'Access-Control-Allow-Origin': '*'
                },
                'body': json.dumps({
                    'videoId': video_id,
                    'status': 'failed',
                    'error': video_record.get('error', 'Unknown error')
                })
            }
        
        # No analysis started yet - start background processing
        logger.info(f"Starting new analysis for video_id={video_id}")
        
        # Get S3 URI
        s3_key = video_record.get('s3Key')
        if not s3_key:
            return {
                'statusCode': 500,
                'headers': {
                    'Content-Type': 'application/json',
                    'Access-Control-Allow-Origin': '*'
                },
                'body': json.dumps({
                    'error': 'Video S3 key not found',
                    'videoId': video_id
                })
            }
        
        s3_uri = f"s3://{VIDEO_BUCKET}/{s3_key}"
        
        # Update status to processing
        update_analysis_status(video_id, 'processing', analysis_dimension=analysis_dimension)
        
        # Invoke this Lambda asynchronously for background processing
        lambda_client.invoke(
            FunctionName=context.function_name,
            InvocationType='Event',  # Async invocation
            Payload=json.dumps({
                'background': True,
                'videoId': video_id,
                'analysisDimension': analysis_dimension,
                's3Uri': s3_uri
            })
        )
        
        logger.info(f"Started background processing for video_id={video_id}")
        
        # Return immediately with processing status
        return {
            'statusCode': 202,
            'headers': {
                'Content-Type': 'application/json',
                'Access-Control-Allow-Origin': '*'
            },
            'body': json.dumps({
                'videoId': video_id,
                'status': 'processing',
                'message': 'Analysis started'
            })
        }
        
    except ClientError as e:
        logger.error('AWS service error', error=e)
        
        # Try to update DynamoDB with error
        if 'videoId' in locals():
            try:
                update_analysis_status(video_id, 'failed', error=str(e))
            except:
                pass
        
        return {
            'statusCode': 500,
            'headers': {
                'Content-Type': 'application/json',
                'Access-Control-Allow-Origin': '*'
            },
            'body': json.dumps({
                'error': 'Internal server error',
                'message': 'Failed to analyze video'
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
        
        # Try to update DynamoDB with error
        if 'videoId' in locals():
            try:
                update_analysis_status(video_id, 'failed', error=str(e))
            except:
                pass
        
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
