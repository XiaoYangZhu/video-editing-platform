#!/bin/bash

TABLE_NAME="video-editing-platform-video-jobs-dev"

echo "🗑️  Cleaning all entries from DynamoDB table: $TABLE_NAME"

# Get all video IDs
VIDEO_IDS=$(aws dynamodb scan --table-name $TABLE_NAME --query 'Items[].videoId.S' --output text)

if [ -z "$VIDEO_IDS" ]; then
    echo "✅ Table is already empty"
    exit 0
fi

echo "Found $(echo $VIDEO_IDS | wc -w) items to delete"

# Delete each item
DELETED_COUNT=0
for VIDEO_ID in $VIDEO_IDS; do
    echo "Deleting videoId: $VIDEO_ID"
    aws dynamodb delete-item \
        --table-name $TABLE_NAME \
        --key "{\"videoId\": {\"S\": \"$VIDEO_ID\"}}" \
        --no-cli-pager > /dev/null 2>&1
    
    if [ $? -eq 0 ]; then
        DELETED_COUNT=$((DELETED_COUNT + 1))
        echo "  ✅ Deleted"
    else
        echo "  ❌ Failed to delete"
    fi
done

echo ""
echo "🎉 Cleanup complete!"
echo "   Deleted: $DELETED_COUNT items"

# Verify table is empty
REMAINING_COUNT=$(aws dynamodb scan --table-name $TABLE_NAME --select COUNT --query 'Count' --output text)
echo "   Remaining items: $REMAINING_COUNT"

if [ "$REMAINING_COUNT" -eq 0 ]; then
    echo "✅ Table is now completely empty"
else
    echo "⚠️  Some items may still remain"
fi