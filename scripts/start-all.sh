#!/bin/bash
# Start all Visit First Monday services

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
LOG_DIR="$PROJECT_ROOT/logs"
PID_DIR="$PROJECT_ROOT/logs/pids"

# Colors
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
RED='\033[0;31m'
NC='\033[0m'

mkdir -p "$LOG_DIR" "$PID_DIR"

echo -e "${BLUE}=== Starting Visit First Monday Services ===${NC}"
echo ""

# Load or detect hardware profile
if [ -z "$HARDWARE_PROFILE" ]; then
    if [ -f "$PROJECT_ROOT/logs/state.json" ]; then
        HARDWARE_PROFILE=$(python3 -c "import json; print(json.load(open('$PROJECT_ROOT/logs/state.json'))['profile']['name'])" 2>/dev/null || echo "mac-mini")
    else
        echo "Running hardware detection..."
        "$SCRIPT_DIR/detect-hardware.sh"
        HARDWARE_PROFILE=$(python3 -c "import json; print(json.load(open('$PROJECT_ROOT/logs/state.json'))['profile']['name'])" 2>/dev/null || echo "mac-mini")
    fi
fi

export HARDWARE_PROFILE
echo -e "Profile: ${YELLOW}$HARDWARE_PROFILE${NC}"
echo ""

# Function to start a service
start_service() {
    local name=$1
    local cmd=$2
    local log_file="$LOG_DIR/${name}.log"
    local pid_file="$PID_DIR/${name}.pid"

    # Check if already running
    if [ -f "$pid_file" ]; then
        old_pid=$(cat "$pid_file")
        if kill -0 "$old_pid" 2>/dev/null; then
            echo -e "  ${YELLOW}!${NC} $name already running (PID: $old_pid)"
            return 0
        fi
    fi

    # Start service
    echo -e "  Starting $name..."
    eval "$cmd" > "$log_file" 2>&1 &
    local pid=$!
    echo $pid > "$pid_file"

    sleep 1

    if kill -0 "$pid" 2>/dev/null; then
        echo -e "  ${GREEN}✓${NC} $name started (PID: $pid)"
    else
        echo -e "  ${RED}✗${NC} $name failed to start"
        echo "    Check log: $log_file"
        return 1
    fi
}

# Update state file with running status
update_state() {
    local service=$1
    local status=$2

    if [ -f "$PROJECT_ROOT/logs/state.json" ]; then
        python3 << EOF
import json
with open('$PROJECT_ROOT/logs/state.json', 'r') as f:
    state = json.load(f)
state['services']['$service'] = '$status'
with open('$PROJECT_ROOT/logs/state.json', 'w') as f:
    json.dump(state, f, indent=2)
EOF
    fi
}

# Start API Server
echo -e "${YELLOW}Starting API Server...${NC}"
cd "$PROJECT_ROOT/services/api-server"
start_service "api-server" "swift run VFMAPIServer"
update_state "api_server" "running"
cd "$PROJECT_ROOT"

# Wait for API to be ready
echo "  Waiting for API server..."
for i in {1..10}; do
    if curl -s http://localhost:3000/health > /dev/null 2>&1; then
        echo -e "  ${GREEN}✓${NC} API server responding"
        break
    fi
    sleep 1
done

# Start File Watcher (if exists)
if [ -f "$PROJECT_ROOT/services/file-watcher/main.py" ]; then
    echo ""
    echo -e "${YELLOW}Starting File Watcher...${NC}"
    cd "$PROJECT_ROOT/services/file-watcher"
    if [ -d "venv" ]; then
        start_service "file-watcher" "./venv/bin/python main.py"
    else
        start_service "file-watcher" "python3 main.py"
    fi
    update_state "file_watcher" "running"
    cd "$PROJECT_ROOT"
fi

# Start Video Processor (if exists)
if [ -f "$PROJECT_ROOT/services/video-processor/main.py" ]; then
    echo ""
    echo -e "${YELLOW}Starting Video Processor...${NC}"
    cd "$PROJECT_ROOT/services/video-processor"
    if [ -d "venv" ]; then
        start_service "video-processor" "./venv/bin/python main.py"
    else
        start_service "video-processor" "python3 main.py"
    fi
    update_state "video_processor" "running"
    cd "$PROJECT_ROOT"
fi

# Start LLM Service (if exists)
if [ -f "$PROJECT_ROOT/services/llm-service/main.py" ]; then
    echo ""
    echo -e "${YELLOW}Starting LLM Service...${NC}"
    cd "$PROJECT_ROOT/services/llm-service"
    if [ -d "venv" ]; then
        start_service "llm-service" "./venv/bin/python main.py"
    else
        start_service "llm-service" "python3 main.py"
    fi
    update_state "llm_service" "running"
    cd "$PROJECT_ROOT"
fi

echo ""
echo -e "${BLUE}═══════════════════════════════════════════════${NC}"
echo -e "${GREEN}Services started!${NC}"
echo ""
echo "  API Server:  http://localhost:3000"
echo "  Health:      http://localhost:3000/health"
echo "  Status:      http://localhost:3000/api/status"
echo ""
echo "  Logs:        $LOG_DIR/"
echo "  PIDs:        $PID_DIR/"
echo ""
echo "Run 'make stop' to stop all services"
