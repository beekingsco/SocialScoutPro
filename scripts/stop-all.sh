#!/bin/bash
# Stop all Visit First Monday services

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
PID_DIR="$PROJECT_ROOT/logs/pids"

# Colors
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m'

echo "=== Stopping Visit First Monday Services ==="
echo ""

# Function to stop a service
stop_service() {
    local name=$1
    local pid_file="$PID_DIR/${name}.pid"

    if [ -f "$pid_file" ]; then
        pid=$(cat "$pid_file")
        if kill -0 "$pid" 2>/dev/null; then
            echo -e "  Stopping $name (PID: $pid)..."
            kill "$pid" 2>/dev/null
            sleep 1

            # Force kill if still running
            if kill -0 "$pid" 2>/dev/null; then
                kill -9 "$pid" 2>/dev/null
            fi

            echo -e "  ${GREEN}✓${NC} $name stopped"
        else
            echo -e "  ${YELLOW}!${NC} $name not running"
        fi
        rm -f "$pid_file"
    else
        echo -e "  ${YELLOW}!${NC} $name PID file not found"
    fi
}

# Update state file
update_state() {
    local service=$1
    local status=$2

    if [ -f "$PROJECT_ROOT/logs/state.json" ]; then
        python3 << EOF 2>/dev/null || true
import json
with open('$PROJECT_ROOT/logs/state.json', 'r') as f:
    state = json.load(f)
state['services']['$service'] = '$status'
with open('$PROJECT_ROOT/logs/state.json', 'w') as f:
    json.dump(state, f, indent=2)
EOF
    fi
}

# Stop all services
stop_service "api-server"
update_state "api_server" "stopped"

stop_service "file-watcher"
update_state "file_watcher" "stopped"

stop_service "video-processor"
update_state "video_processor" "stopped"

stop_service "llm-service"
update_state "llm_service" "stopped"

# Also kill any orphaned processes
pkill -f "VFMAPIServer" 2>/dev/null || true

echo ""
echo -e "${GREEN}All services stopped.${NC}"
