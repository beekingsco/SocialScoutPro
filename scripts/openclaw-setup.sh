#!/bin/bash
# OpenClaw Integration Setup

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"

# Colors
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

echo -e "${BLUE}=== OpenClaw Integration Setup ===${NC}"
echo ""

# Create task queue directories
echo "Creating task directories..."
mkdir -p "$PROJECT_ROOT/openclaw/tasks/queue"
mkdir -p "$PROJECT_ROOT/openclaw/tasks/completed"
mkdir -p "$PROJECT_ROOT/openclaw/tasks/failed"
mkdir -p "$PROJECT_ROOT/openclaw/webhooks"

# Create sample task
echo "Creating sample task template..."
cat > "$PROJECT_ROOT/openclaw/tasks/sample-task.json" << 'EOF'
{
  "id": "task-001",
  "type": "process_video",
  "priority": 5,
  "payload": {
    "video_path": "data/uploads/example.mp4",
    "user_id": "user-123",
    "brand_id": "brand-456",
    "options": {
      "max_clips": 3,
      "target_duration": 30,
      "add_captions": true
    }
  },
  "created_at": "2025-01-15T10:00:00Z"
}
EOF

# Create webhook configuration
echo "Creating webhook templates..."
cat > "$PROJECT_ROOT/openclaw/webhooks/video-complete.json" << 'EOF'
{
  "event": "video_processing_complete",
  "url": "YOUR_WEBHOOK_URL",
  "method": "POST",
  "headers": {
    "Content-Type": "application/json",
    "X-OpenClaw-Signature": "{{signature}}"
  },
  "payload_template": {
    "job_id": "{{job_id}}",
    "video_name": "{{video_name}}",
    "clips_generated": "{{clips_count}}",
    "output_paths": "{{output_paths}}",
    "completed_at": "{{timestamp}}"
  }
}
EOF

# Generate API key if not exists
if [ -z "$OPENCLAW_API_KEY" ]; then
    API_KEY=$(openssl rand -hex 32)
    echo ""
    echo -e "${YELLOW}Generated OpenClaw API Key:${NC}"
    echo "  $API_KEY"
    echo ""
    echo "Add to your environment:"
    echo "  export OPENCLAW_API_KEY=\"$API_KEY\""
fi

echo ""
echo -e "${GREEN}OpenClaw setup complete!${NC}"
echo ""
echo "Task queue:     openclaw/tasks/queue/"
echo "Configuration:  config/openclaw.yml"
echo ""
echo "API Endpoints for agent control:"
echo "  GET  /health              - System health"
echo "  GET  /api/status          - Full status"
echo "  POST /api/process-video   - Queue video"
echo "  GET  /api/jobs            - List jobs"
echo "  POST /api/openclaw/webhook - Receive tasks"
