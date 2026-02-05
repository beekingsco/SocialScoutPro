#!/bin/bash
# Hardware Detection Script for Visit First Monday
# Auto-detects Mac Mini vs Mac Studio and sets appropriate profile

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
STATE_FILE="$PROJECT_ROOT/logs/state.json"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

echo -e "${BLUE}=== Visit First Monday Hardware Detection ===${NC}"
echo ""

# Get system info
TOTAL_RAM_BYTES=$(sysctl -n hw.memsize 2>/dev/null || echo "0")
TOTAL_RAM_GB=$((TOTAL_RAM_BYTES / 1073741824))
CPU_BRAND=$(sysctl -n machdep.cpu.brand_string 2>/dev/null || echo "Unknown")
MODEL_ID=$(sysctl -n hw.model 2>/dev/null || echo "Unknown")
CPU_CORES=$(sysctl -n hw.ncpu 2>/dev/null || echo "0")

# Detect chip type
if [[ "$CPU_BRAND" == *"Apple M3 Ultra"* ]]; then
    CHIP_TYPE="M3 Ultra"
elif [[ "$CPU_BRAND" == *"Apple M3 Max"* ]]; then
    CHIP_TYPE="M3 Max"
elif [[ "$CPU_BRAND" == *"Apple M3 Pro"* ]]; then
    CHIP_TYPE="M3 Pro"
elif [[ "$CPU_BRAND" == *"Apple M3"* ]]; then
    CHIP_TYPE="M3"
elif [[ "$CPU_BRAND" == *"Apple M2 Ultra"* ]]; then
    CHIP_TYPE="M2 Ultra"
elif [[ "$CPU_BRAND" == *"Apple M2"* ]]; then
    CHIP_TYPE="M2"
elif [[ "$CPU_BRAND" == *"Apple M1"* ]]; then
    CHIP_TYPE="M1"
else
    CHIP_TYPE="Intel/Unknown"
fi

# Detect machine type
if [[ "$MODEL_ID" == *"MacStudio"* ]] || [[ "$MODEL_ID" == *"Mac14,13"* ]] || [[ "$MODEL_ID" == *"Mac14,14"* ]]; then
    MACHINE_TYPE="Mac Studio"
elif [[ "$MODEL_ID" == *"Macmini"* ]] || [[ "$MODEL_ID" == *"Mac14,3"* ]] || [[ "$MODEL_ID" == *"Mac14,12"* ]]; then
    MACHINE_TYPE="Mac Mini"
else
    MACHINE_TYPE="Unknown Mac"
fi

# Check for Metal support
METAL_SUPPORT="false"
if system_profiler SPDisplaysDataType 2>/dev/null | grep -q "Metal"; then
    METAL_SUPPORT="true"
fi

# Determine hardware profile
if [[ $TOTAL_RAM_GB -ge 128 ]] && [[ "$CHIP_TYPE" == *"Ultra"* ]]; then
    PROFILE="mac-studio"
    PROFILE_DESC="Production (Full Power)"
    MAX_CONCURRENT=8
    MAX_RESOLUTION="4K"
    CODEC="h265"
    LLM_MODE="local"
elif [[ $TOTAL_RAM_GB -ge 64 ]]; then
    PROFILE="mac-studio"
    PROFILE_DESC="Production (High Memory)"
    MAX_CONCURRENT=4
    MAX_RESOLUTION="4K"
    CODEC="h265"
    LLM_MODE="local"
elif [[ $TOTAL_RAM_GB -ge 32 ]]; then
    PROFILE="mac-mini"
    PROFILE_DESC="Development (Medium Memory)"
    MAX_CONCURRENT=2
    MAX_RESOLUTION="1080p"
    CODEC="h264"
    LLM_MODE="claude-api"
else
    PROFILE="mac-mini"
    PROFILE_DESC="Testing (Low Memory)"
    MAX_CONCURRENT=1
    MAX_RESOLUTION="1080p"
    CODEC="h264"
    LLM_MODE="claude-api"
fi

# Display results
echo -e "${GREEN}Hardware Detected:${NC}"
echo "  Machine:     $MACHINE_TYPE"
echo "  Chip:        $CHIP_TYPE"
echo "  RAM:         ${TOTAL_RAM_GB}GB"
echo "  CPU Cores:   $CPU_CORES"
echo "  Metal:       $METAL_SUPPORT"
echo ""
echo -e "${YELLOW}Profile Selected: $PROFILE${NC}"
echo "  Description:    $PROFILE_DESC"
echo "  Max Concurrent: $MAX_CONCURRENT video(s)"
echo "  Max Resolution: $MAX_RESOLUTION"
echo "  Video Codec:    $CODEC"
echo "  LLM Mode:       $LLM_MODE"
echo ""

# Create state file
mkdir -p "$PROJECT_ROOT/logs"
cat > "$STATE_FILE" << EOF
{
  "hardware": {
    "machine_type": "$MACHINE_TYPE",
    "chip": "$CHIP_TYPE",
    "ram_gb": $TOTAL_RAM_GB,
    "cpu_cores": $CPU_CORES,
    "metal_support": $METAL_SUPPORT,
    "model_id": "$MODEL_ID"
  },
  "profile": {
    "name": "$PROFILE",
    "description": "$PROFILE_DESC",
    "config_file": "config/$PROFILE.yml"
  },
  "limits": {
    "max_concurrent_jobs": $MAX_CONCURRENT,
    "max_resolution": "$MAX_RESOLUTION",
    "video_codec": "$CODEC",
    "llm_mode": "$LLM_MODE"
  },
  "services": {
    "api_server": "stopped",
    "video_processor": "stopped",
    "llm_service": "stopped",
    "file_watcher": "stopped"
  },
  "detected_at": "$(date -u +"%Y-%m-%dT%H:%M:%SZ")"
}
EOF

echo -e "${GREEN}State written to: logs/state.json${NC}"
echo ""

# Export for other scripts
export HARDWARE_PROFILE="$PROFILE"
export VFM_RAM_GB="$TOTAL_RAM_GB"
export VFM_MAX_CONCURRENT="$MAX_CONCURRENT"
export VFM_LLM_MODE="$LLM_MODE"

echo -e "${BLUE}Run 'make test-mini' to start in Mac Mini mode${NC}"
echo -e "${BLUE}Run 'make start' to start all services${NC}"
