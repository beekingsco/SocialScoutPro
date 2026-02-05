# Visit First Monday - Video Processing System
# Usage: make <target>

.PHONY: all setup setup-quick detect test-mini test-studio api video-proc start stop clean test-video

# Default target
all: detect

# Full setup (creates venvs, builds everything)
setup:
	@echo "Setting up Visit First Monday..."
	@chmod +x scripts/*.sh
	@echo "Creating Python virtual environments..."
	@python3 -m venv services/video-processor/venv
	@services/video-processor/venv/bin/pip install -q -r services/video-processor/requirements.txt
	@echo "Building API server..."
	@cd services/api-server && swift build
	@echo ""
	@echo "Setup complete. Run 'make detect' to check hardware."

# Quick setup (no venvs, uses system Python)
setup-quick:
	@echo "Quick setup (using system Python)..."
	@chmod +x scripts/*.sh
	@pip3 install -q PyYAML anthropic 2>/dev/null || true
	@cd services/api-server && swift build
	@echo "Quick setup complete."

# Detect hardware and set profile
detect:
	@./scripts/detect-hardware.sh

# Test on Mac Mini (16GB mode)
test-mini:
	@./scripts/test-mac-mini.sh

# Test on Mac Studio (full power)
test-studio:
	@HARDWARE_PROFILE=mac-studio ./scripts/start-all.sh

# Build and run API server only
api:
	@cd services/api-server && swift run

# Run video processor only (with venv)
video-proc:
	@cd services/video-processor && ./venv/bin/python main.py

# Run video processor (system Python)
video-proc-sys:
	@python3 services/video-processor/main.py

# Test video processor modules
test-video:
	@python3 services/video-processor/test_processor.py

# Run file watcher only (system Python)
file-watch:
	@python3 services/file-watcher/main.py

# Test file watcher modules
test-watcher:
	@python3 services/file-watcher/test_watcher.py

# Run LLM service
llm:
	@python3 services/llm-service/main.py

# Test LLM service modules
test-llm:
	@python3 services/llm-service/test_llm.py

# Run all tests
test-all:
	@echo "=== Testing Video Processor ===" && python3 services/video-processor/test_processor.py
	@echo ""
	@echo "=== Testing File Watcher ===" && python3 services/file-watcher/test_watcher.py
	@echo ""
	@echo "=== Testing LLM Service ===" && python3 services/llm-service/test_llm.py

# Start all services
start:
	@./scripts/start-all.sh

# Stop all services
stop:
	@./scripts/stop-all.sh

# Run health check
health:
	@curl -s http://localhost:3000/health | python3 -m json.tool || echo "API not running"

# Check system status
status:
	@curl -s http://localhost:3000/api/status | python3 -m json.tool || echo "API not running"

# Clean build artifacts
clean:
	@rm -rf services/api-server/.build
	@rm -rf services/*/__pycache__
	@rm -rf logs/*.log
	@echo "Cleaned build artifacts"

# Initialize database
init-db:
	@python3 scripts/init-database.py

# OpenClaw setup
openclaw-setup:
	@./scripts/openclaw-setup.sh

# Check all dependencies
deps:
	@echo "Checking dependencies..."
	@echo -n "  swift: " && (command -v swift > /dev/null && echo "✓" || echo "✗ (install Xcode)")
	@echo -n "  python3: " && (command -v python3 > /dev/null && echo "✓" || echo "✗")
	@echo -n "  ffmpeg: " && (command -v ffmpeg > /dev/null && echo "✓" || echo "✗ (brew install ffmpeg)")
	@echo -n "  ffprobe: " && (command -v ffprobe > /dev/null && echo "✓" || echo "✗")
	@echo ""
	@echo "Python packages:"
	@echo -n "  PyYAML: " && (python3 -c "import yaml" 2>/dev/null && echo "✓" || echo "✗")
	@echo -n "  anthropic: " && (python3 -c "import anthropic" 2>/dev/null && echo "✓ (optional)" || echo "✗ (pip3 install anthropic)")

# Install system dependencies (macOS)
install-deps:
	@echo "Installing dependencies with Homebrew..."
	brew install ffmpeg python3
	pip3 install PyYAML anthropic
	@echo "Done. Run 'make setup-quick' to finish setup."
