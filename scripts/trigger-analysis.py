#!/usr/bin/env python3
"""
Script to trigger video analysis processing
This can be run manually or scheduled to process pending analysis requests
"""
import json
import boto3
import sys
from datetime import datetime

def trigger_analysis(video_id, analysis_dimension):
    """Trigger analysis for a specific video"""
    
    # Initialize clients
    lambda_client = boto3.client('lambda')
    
    # Prepare payload for async analysis
    payload = {
        'source': 'async_analysis',
        'videoId': video_id,
        'analysisDimension': analysis_dimension,
        's3Uri': f's3://video-editing-platform-videos-993602015689-dev/{video_id}/original.mp4'
    }
    
    try:
        # Invoke analysis lambda
        response = lambda_client.invoke(
            FunctionName='video-editing-platform-analysis-dev',
            InvocationType='Event',  # Asynchronous
            Payload=json.dumps(payload)
        )
        
        print(f"✓ Analysis triggered for video {video_id}")
        print(f"  Status Code: {response['StatusCode']}")
        return True
        
    except Exception as e:
        print(f"✗ Failed to trigger analysis for video {video_id}: {str(e)}")
        return False

def scan_pending_analysis():
    """Scan DynamoDB for videos with analysisStatus = 'processing' and trigger analysis"""
    
    dynamodb = boto3.resource('dynamodb')
    table = dynamodb.Table('video-editing-platform-video-jobs-dev')
    
    try:
        # Scan for videos with processing status
        response = table.scan(
            FilterExpression='analysisStatus = :status',
            ExpressionAttributeValues={':status': 'processing'}
        )
        
        videos = response.get('Items', [])
        print(f"Found {len(videos)} videos with pending analysis")
        
        success_count = 0
        for video in videos:
            video_id = video['videoId']
            analysis_dimension = video.get('analysisDimension', 'Identify all speaking segments')
            
            print(f"\nProcessing video: {video_id}")
            print(f"  Analysis dimension: {analysis_dimension}")
            
            if trigger_analysis(video_id, analysis_dimension):
                success_count += 1
        
        print(f"\n✓ Successfully triggered analysis for {success_count}/{len(videos)} videos")
        
    except Exception as e:
        print(f"✗ Error scanning for pending analysis: {str(e)}")

if __name__ == '__main__':
    if len(sys.argv) > 1:
        # Trigger analysis for specific video
        video_id = sys.argv[1]
        analysis_dimension = sys.argv[2] if len(sys.argv) > 2 else 'Identify all speaking segments'
        trigger_analysis(video_id, analysis_dimension)
    else:
        # Scan for pending analysis
        scan_pending_analysis()