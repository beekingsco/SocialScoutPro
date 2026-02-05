#!/bin/bash
# Test script for Mac Mini (16GB) mode
# Validates system can run within memory constraints

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

echo -e "${BLUE}=== Visit First Monday - Mac Mini Test Mode ===${NC}"
echo ""

# Force Mac Mini profile
export HARDWARE_PROFILE="mac-mini"
export VFM_RAM_GB="16"
export VFM_MAX_CONCURRENT="1"
export VFM_LLM_MODE="claude-api"
export VFM_API_PORT="3000"

cd "$PROJECT_ROOT"

# Run hardware detection
echo -e "${YELLOW}Step 1: Hardware Detection${NC}"
./scripts/detect-hardware.sh
echo ""

# Check dependencies
echo -e "${YELLOW}Step 2: Checking Dependencies${NC}"

check_dependency() {
    if command -v "$1" &> /dev/null; then
        echo -e "  ${GREEN}✓${NC} $1 found"
        return 0
    else
        echo -e "  ${RED}✗${NC} $1 not found"
        return 1
    fi
}

DEPS_OK=true
check_dependency "swift" || DEPS_OK=false
check_dependency "python3" || DEPS_OK=false
check_dependency "ffmpeg" || DEPS_OK=false
check_dependency "ffprobe" || DEPS_OK=false

if [ "$DEPS_OK" = false ]; then
    echo ""
    echo -e "${RED}Missing dependencies. Please install them first.${NC}"
    echo "  brew install python3 ffmpeg"
    echo "  (Swift should be included with Xcode)"
    exit 1
fi
echo ""

# Build API server
echo -e "${YELLOW}Step 3: Building API Server${NC}"
cd "$PROJECT_ROOT/services/api-server"

if swift build 2>&1; then
    echo -e "  ${GREEN}✓${NC} API server built successfully"
else
    echo -e "  ${RED}✗${NC} API server build failed"
    exit 1
fi
echo ""

# Start API server in background
echo -e "${YELLOW}Step 4: Starting API Server${NC}"
cd "$PROJECT_ROOT"

# Kill any existing instance
pkill -f "VFMAPIServer" 2>/dev/null || true
sleep 1

# Start server
cd "$PROJECT_ROOT/services/api-server"
swift run VFMAPIServer &
SERVER_PID=$!
cd "$PROJECT_ROOT"

echo "  Server PID: $SERVER_PID"
echo "  Waiting for server to start..."
sleep 3

# Test health endpoint
echo ""
echo -e "${YELLOW}Step 5: Testing Endpoints${NC}"

test_endpoint() {
    local method=$1
    local url=$2
    local expected=$3
    local description=$4

    response=$(curl -s -X "$method" "$url" 2>/dev/null || echo "FAILED")

    if echo "$response" | grep -q "$expected"; then
        echo -e "  ${GREEN}✓${NC} $description"
        return 0
    else
        echo -e "  ${RED}✗${NC} $description"
        echo "    Response: $response"
        return 1
    fi
}

TESTS_PASSED=true

test_endpoint "GET" "http://localhost:3000/health" "healthy" "Health check" || TESTS_PASSED=false
test_endpoint "GET" "http://localhost:3000/api/status" "operational" "Status endpoint" || TESTS_PASSED=false

# Test with curl verbose for debugging if needed
echo ""
echo -e "${YELLOW}Step 6: Memory Check${NC}"

# Get current memory usage
MEM_USED=$(ps -o rss= -p $SERVER_PID 2>/dev/null | tr -d ' ')
if [ -n "$MEM_USED" ]; then
    MEM_MB=$((MEM_USED / 1024))
    echo "  API Server memory: ${MEM_MB}MB"

    if [ $MEM_MB -lt 500 ]; then
        echo -e "  ${GREEN}✓${NC} Memory usage acceptable for Mac Mini"
    else
        echo -e "  ${YELLOW}!${NC} Memory usage higher than expected"
    fi
fi

# Cleanup
echo ""
echo -e "${YELLOW}Step 7: Cleanup${NC}"
kill $SERVER_PID 2>/dev/null || true
echo "  Server stopped"

# Summary
echo ""
echo -e "${BLUE}═══════════════════════════════════════════════${NC}"
if [ "$TESTS_PASSED" = true ]; then
    echo -e "${GREEN}All tests passed!${NC}"
    echo ""
    echo "System is ready for Mac Mini (16GB) operation."
    echo ""
    echo "Next steps:"
    echo "  1. Set ANTHROPIC_API_KEY environment variable"
    echo "  2. Run 'make start' to start all services"
    echo "  3. Drop videos in data/uploads/"
else
    echo -e "${RED}Some tests failed.${NC}"
    echo "Check the output above for details."
    exit 1
fi
