#!/bin/bash

TABLE_NAME="video-editing-platform-video-jobs-dev"
REGION="us-west-2"

echo "Fetching all video IDs from DynamoDB..."
VIDEO_IDS=$(aws dynamodb scan \
  --table-name $TABLE_NAME \
  --region $REGION \
  --projection-expression "videoId" \
  --output json | jq -r '.Items[].videoId.S')

if [ -z "$VIDEO_IDS" ]; then
  echo "No entries found in the database."
  exit 0
fi

COUNT=$(echo "$VIDEO_IDS" | wc -l)
echo "Found $COUNT entries to delete."

DELETED=0
for VIDEO_ID in $VIDEO_IDS; do
  echo "Deleting video_id: $VIDEO_ID"
  aws dynamodb delete-item \
    --table-name $TABLE_NAME \
    --region $REGION \
    --key "{\"videoId\": {\"S\": \"$VIDEO_ID\"}}" \
    --output json > /dev/null
  
  if [ $? -eq 0 ]; then
    ((DELETED++))
    echo "  ✓ Deleted ($DELETED/$COUNT)"
  else
    echo "  ✗ Failed to delete"
  fi
done

echo ""
echo "Cleanup complete! Deleted $DELETED out of $COUNT entries."
