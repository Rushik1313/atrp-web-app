#!/bin/bash

# 🚀 ATRP Webapp Startup Script
# This script starts the Flask webapp with proper environment setup

echo "🧪 Starting ATRP Research Hub Webapp..."

# Check if we're in the right directory
if [ ! -f "app.py" ]; then
    echo "❌ Error: app.py not found. Please run this script from the atrp_webapp directory."
    exit 1
fi

# Activate conda environment
echo "🔧 Activating ATRP conda environment..."
conda activate ATRP

# Set Python path for conversational system
echo "📚 Setting up Python path for ATRP_Databank..."
export PYTHONPATH="../ATRP_Databank:$PYTHONPATH"

# Start Flask app
echo "🚀 Starting Flask application..."
echo "📱 Webapp will be available at: http://127.0.0.1:5001"
echo "📊 Dashboard available at: http://127.0.0.1:5001/dashboard"
echo "📚 Library available at: http://127.0.0.1:5001/library"
echo "📈 Analytics available at: http://127.0.0.1:5001/analytics"
echo ""
echo "Press Ctrl+C to stop the server"
echo ""

python app.py
