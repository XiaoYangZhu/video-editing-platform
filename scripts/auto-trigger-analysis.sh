#!/bin/bash

# Auto-trigger analysis script
# This script runs the analysis trigger every 30 seconds to process pending analysis requests

echo "Starting auto-trigger analysis daemon..."
echo "Press Ctrl+C to stop"

while true; do
    echo "$(date): Checking for pending analysis requests..."
    
    # Run the trigger script
    python3 "$(dirname "$0")/trigger-analysis.py"
    
    # Wait 30 seconds before next check
    sleep 30
done