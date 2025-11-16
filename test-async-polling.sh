#!/bin/bash

# Test async/polling pattern for video analysis

API_URL="https://0g7f16nw1e.execute-api.us-west-2.amazonaws.com/dev"
VIDEO_ID="edbe2b1a-6045-4d3d-960d-54ed8eced4a1"

echo "=== Testing Async/Polling Pattern ==="
echo ""

# Step 1: Start analysis (should return 202 immediately)
echo "Step 1: Starting analysis..."
RESPONSE=$(curl -s -w "\n%{http_code}" -X POST "${API_URL}/analyze" \
  -H "Content-Type: application/json" \
  -d "{\"videoId\": \"${VIDEO_ID}\", \"analysisDimension\": \"Extract exciting moments\"}")

HTTP_CODE=$(echo "$RESPONSE" | tail -n 1)
BODY=$(echo "$RESPONSE" | sed '$d')

echo "HTTP Status: $HTTP_CODE"
echo "Response: $BODY"
echo ""

if [ "$HTTP_CODE" != "202" ]; then
  echo "❌ Expected 202 status, got $HTTP_CODE"
  exit 1
fi

echo "✅ Analysis started successfully"
echo ""

# Step 2: Poll for status (should return 202 while processing)
echo "Step 2: Polling for status..."
MAX_POLLS=60  # 5 minutes max (60 * 5 seconds)
POLL_COUNT=0

while [ $POLL_COUNT -lt $MAX_POLLS ]; do
  sleep 5
  POLL_COUNT=$((POLL_COUNT + 1))
  
  echo "Poll attempt $POLL_COUNT..."
  
  RESPONSE=$(curl -s -w "\n%{http_code}" -X POST "${API_URL}/analyze" \
    -H "Content-Type: application/json" \
    -d "{\"videoId\": \"${VIDEO_ID}\", \"analysisDimension\": \"Extract exciting moments\"}")
  
  HTTP_CODE=$(echo "$RESPONSE" | tail -n 1)
  BODY=$(echo "$RESPONSE" | sed '$d')
  
  STATUS=$(echo "$BODY" | jq -r '.status')
  
  echo "Status: $STATUS"
  
  if [ "$STATUS" = "completed" ]; then
    echo ""
    echo "✅ Analysis completed!"
    echo "Results:"
    echo "$BODY" | jq '.analysisResult'
    exit 0
  elif [ "$STATUS" = "failed" ]; then
    echo ""
    echo "❌ Analysis failed"
    echo "$BODY" | jq '.error'
    exit 1
  fi
done

echo ""
echo "❌ Timeout: Analysis did not complete within 5 minutes"
exit 1
