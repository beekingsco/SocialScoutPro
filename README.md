# Visit First Monday

Automated video processing system for First Monday Trade Days vendors. Creates social media clips from uploaded videos with AI-powered clip suggestions, captions, and scheduling.

## Features

- **Auto-detect hardware** - Configures for Mac Mini (16GB) or Mac Studio (192GB)
- **Video processing** - Scene detection, transcription, auto-editing with FFmpeg
- **AI clip suggestions** - Claude API analyzes videos and recommends engaging clips
- **Caption generation** - Platform-optimized captions with trending hashtags
- **Brand customization** - Colors, fonts, logos per vendor
- **OpenClaw integration** - Full API control for agent automation

## Architecture

```
┌─────────────────┐     ┌─────────────────┐     ┌─────────────────┐
│   File Watcher  │────▶│ Video Processor │────▶│   LLM Service   │
│   (FSEvents)    │     │ (FFmpeg/Python) │     │ (Claude API)    │
└─────────────────┘     └─────────────────┘     └─────────────────┘
         │                       │                       │
         └───────────────────────┼───────────────────────┘
                                 ▼
                    ┌─────────────────────┐
                    │    API Server       │
                    │   (Swift/Vapor)     │
                    │    Port 3000        │
                    └─────────────────────┘
```

## Quick Start

```bash
# Check dependencies
make deps

# Detect hardware and set profile
make detect

# Run all tests
make test-all

# Start all services
make start
```

## Requirements

- macOS 13+ (Ventura or later)
- Xcode / Swift 5.9+
- Python 3.9+
- FFmpeg (`brew install ffmpeg`)
- Anthropic API key (for Claude)

## Hardware Profiles

### Mac Mini (16GB) - Testing Mode
- 1 concurrent video job
- 1080p max resolution
- h264 codec
- Claude API for LLM

### Mac Studio (192GB) - Production Mode
- 8 concurrent video jobs
- 4K resolution
- h265 codec
- Local Kimi2.5 LLM

## Project Structure

```
visit-first-monday/
├── services/
│   ├── api-server/          # Vapor REST API (Swift)
│   ├── video-processor/     # FFmpeg pipeline (Python)
│   ├── llm-service/         # LLM adapter (Python)
│   └── file-watcher/        # FSEvents monitor (Python)
├── config/
│   ├── mac-mini.yml         # Low-memory profile
│   ├── mac-studio.yml       # Production profile
│   └── openclaw.yml         # Agent settings
├── data/
│   ├── uploads/             # Drop videos here
│   ├── processing/          # Work directory
│   └── output/              # Finished clips
└── scripts/
    ├── detect-hardware.sh   # Auto-detect Mac type
    ├── start-all.sh         # Boot services
    └── stop-all.sh          # Stop services
```

## Services

### API Server (Port 3000)
Swift/Vapor REST API for system control.

```bash
make api                    # Run API server
curl localhost:3000/health  # Health check
```

### Video Processor
Python service for FFmpeg-based video processing.

```bash
make video-proc-sys         # Run with system Python
make test-video             # Run tests
```

### File Watcher
Monitors `data/uploads/` and triggers processing.

```bash
make file-watch             # Run file watcher
make test-watcher           # Run tests
```

### LLM Service (Port 8081)
Unified interface for Claude API and local LLMs.

```bash
export ANTHROPIC_API_KEY='your-key'
make llm                    # Run LLM service
make test-llm               # Run tests
```

## Configuration

### Environment Variables

```bash
# Required for LLM
export ANTHROPIC_API_KEY='sk-ant-...'

# Optional overrides
export HARDWARE_PROFILE='mac-mini'    # Force profile
export VFM_LLM_MODE='claude-api'      # or 'local'
export VFM_API_PORT='3000'            # API port
```

### Config Files

- `config/mac-mini.yml` - Low-memory settings
- `config/mac-studio.yml` - Production settings
- `config/openclaw.yml` - Agent integration

## API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/health` | GET | Health check |
| `/api/status` | GET | System status |
| `/api/process-video` | POST | Queue video |
| `/api/jobs` | GET | List jobs |
| `/api/timeline` | GET | Scheduled posts |
| `/api/openclaw/webhook` | POST | Agent tasks |

## OpenClaw Integration

The system exposes full REST control for AI agents:

```yaml
# Task queue: openclaw/tasks/queue/
# State file: logs/state.json
# Webhooks: video_complete, error_occurred
```

See `config/openclaw.yml` for full configuration.

## Development

```bash
# Run all tests
make test-all

# Clean build artifacts
make clean

# Check dependencies
make deps

# Install dependencies (macOS)
make install-deps
```

## License

Private - First Monday Trade Days
