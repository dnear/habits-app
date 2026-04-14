#!/bin/bash

# Development run script for Habit Tracker
# Usage: ./run.sh [port]

PORT=${1:-5000}

echo "🚀 Starting Habit Tracker in development mode..."
echo "   Port: $PORT"
echo "   URL: http://localhost:$PORT"
echo ""

# Check if virtual environment exists
if [ -d "venv" ]; then
    source venv/bin/activate
fi

# Set development environment
export FLASK_ENV=development
export FLASK_DEBUG=1

# Run the app
python app.py
