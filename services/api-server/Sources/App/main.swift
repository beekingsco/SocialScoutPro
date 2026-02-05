import Vapor
import Foundation

// MARK: - Configuration

struct ServerConfig {
    let profile: String
    let port: Int
    let host: String
    let configPath: String

    static func load() -> ServerConfig {
        let profile = ProcessInfo.processInfo.environment["HARDWARE_PROFILE"] ?? "mac-mini"
        let port = Int(ProcessInfo.processInfo.environment["VFM_API_PORT"] ?? "3000") ?? 3000
        let host = profile == "mac-studio" ? "0.0.0.0" : "127.0.0.1"

        return ServerConfig(
            profile: profile,
            port: port,
            host: host,
            configPath: "config/\(profile).yml"
        )
    }
}

// MARK: - State Management

actor SystemState {
    static let shared = SystemState()

    private var services: [String: String] = [
        "api_server": "running",
        "video_processor": "stopped",
        "llm_service": "stopped",
        "file_watcher": "stopped"
    ]

    private var activeJobs: Int = 0
    private var queueLength: Int = 0

    func getStatus() -> [String: Any] {
        return [
            "services": services,
            "jobs": [
                "active": activeJobs,
                "queued": queueLength
            ]
        ]
    }

    func updateService(_ name: String, status: String) {
        services[name] = status
    }

    func incrementJobs() { activeJobs += 1 }
    func decrementJobs() { activeJobs = max(0, activeJobs - 1) }
    func setQueueLength(_ length: Int) { queueLength = length }
}

// MARK: - Response Models

struct HealthResponse: Content {
    let status: String
    let service: String
    let version: String
    let profile: String
    let timestamp: String
}

struct StatusResponse: Content {
    let status: String
    let profile: String
    let hardware: HardwareInfo
    let services: [String: String]
    let jobs: JobStats
    let uptime: Double
}

struct HardwareInfo: Content {
    let ramGB: Int
    let maxConcurrent: Int
    let llmMode: String
}

struct JobStats: Content {
    let active: Int
    let queued: Int
    let completed: Int
}

struct ProcessVideoRequest: Content {
    let videoPath: String
    let userId: String?
    let brandId: String?
    let options: ProcessingOptions?
}

struct ProcessingOptions: Content {
    let maxClips: Int?
    let targetDuration: Int?
    let addCaptions: Bool?
}

struct ProcessVideoResponse: Content {
    let jobId: String
    let status: String
    let message: String
    let estimatedDuration: Int?
}

struct ErrorResponse: Content {
    let error: Bool
    let message: String
    let code: String
}

struct OpenClawWebhookRequest: Content {
    let event: String
    let taskId: String?
    let payload: [String: String]?
}

struct TimelineResponse: Content {
    let posts: [ScheduledPost]
    let total: Int
}

struct ScheduledPost: Content {
    let id: String
    let platform: String
    let scheduledTime: String
    let status: String
}

struct ServiceStatusResponse: Content {
    let service: String
    let status: String
}

struct JobListItem: Content {
    let jobId: String
    let status: String
    let videoPath: String?
    let createdAt: String?
}

// MARK: - Job Queue Manager (File-Based)

actor JobQueueManager {
    static let shared = JobQueueManager()

    private var queueFilePath: String {
        // Match the Python services queue location
        let projectRoot = FileManager.default.currentDirectoryPath
            .components(separatedBy: "/services/").first ?? FileManager.default.currentDirectoryPath
        return "\(projectRoot)/data/jobs/queue.json"
    }

    struct QueueData: Codable {
        var jobs: [JobData]
    }

    struct JobData: Codable {
        var id: String
        var video_path: String
        var status: String
        var user_id: String?
        var brand_id: String?
        var options: [String: String]?
        var created_at: String?
        var started_at: String?
        var completed_at: String?
        var error: String?
    }

    private func readQueue() -> QueueData {
        guard let data = FileManager.default.contents(atPath: queueFilePath),
              let queue = try? JSONDecoder().decode(QueueData.self, from: data) else {
            return QueueData(jobs: [])
        }
        return queue
    }

    private func writeQueue(_ queue: QueueData) {
        guard let data = try? JSONEncoder().encode(queue) else { return }
        let url = URL(fileURLWithPath: queueFilePath)

        // Ensure directory exists
        try? FileManager.default.createDirectory(
            at: url.deletingLastPathComponent(),
            withIntermediateDirectories: true
        )

        try? data.write(to: url)
    }

    func enqueue(videoPath: String, userId: String?, brandId: String?, options: [String: String]?) -> JobData {
        var queue = readQueue()

        let jobId = UUID().uuidString.lowercased().prefix(12)
        let job = JobData(
            id: String(jobId),
            video_path: videoPath,
            status: "pending",
            user_id: userId,
            brand_id: brandId,
            options: options,
            created_at: ISO8601DateFormatter().string(from: Date())
        )

        queue.jobs.append(job)
        writeQueue(queue)

        return job
    }

    func getJob(id: String) -> JobData? {
        let queue = readQueue()
        return queue.jobs.first { $0.id == id }
    }

    func getAllJobs(status: String? = nil, limit: Int = 50) -> [JobData] {
        let queue = readQueue()
        var jobs = queue.jobs

        if let status = status {
            jobs = jobs.filter { $0.status == status }
        }

        // Sort by created_at descending
        jobs.sort { ($0.created_at ?? "") > ($1.created_at ?? "") }

        return Array(jobs.prefix(limit))
    }

    func getStats() -> (pending: Int, processing: Int, completed: Int, failed: Int) {
        let queue = readQueue()
        let pending = queue.jobs.filter { $0.status == "pending" }.count
        let processing = queue.jobs.filter { $0.status == "processing" }.count
        let completed = queue.jobs.filter { $0.status == "completed" }.count
        let failed = queue.jobs.filter { $0.status == "failed" }.count
        return (pending, processing, completed, failed)
    }
}

// MARK: - Routes

func routes(_ app: Application, config: ServerConfig) throws {
    let startTime = Date()

    // Health check endpoint
    app.get("health") { req -> HealthResponse in
        return HealthResponse(
            status: "healthy",
            service: "vfm-api-server",
            version: "1.0.0",
            profile: config.profile,
            timestamp: ISO8601DateFormatter().string(from: Date())
        )
    }

    // API group
    let api = app.grouped("api")

    // System status
    api.get("status") { req async -> StatusResponse in
        let ramGB = Int(ProcessInfo.processInfo.environment["VFM_RAM_GB"] ?? "16") ?? 16
        let maxConcurrent = Int(ProcessInfo.processInfo.environment["VFM_MAX_CONCURRENT"] ?? "1") ?? 1
        let llmMode = ProcessInfo.processInfo.environment["VFM_LLM_MODE"] ?? "claude-api"

        // Get real job stats from shared queue
        let stats = await JobQueueManager.shared.getStats()

        return StatusResponse(
            status: "operational",
            profile: config.profile,
            hardware: HardwareInfo(
                ramGB: ramGB,
                maxConcurrent: maxConcurrent,
                llmMode: llmMode
            ),
            services: [
                "api_server": "running",
                "video_processor": "stopped",
                "llm_service": "stopped",
                "file_watcher": "stopped"
            ],
            jobs: JobStats(
                active: stats.processing,
                queued: stats.pending,
                completed: stats.completed
            ),
            uptime: Date().timeIntervalSince(startTime)
        )
    }

    // Process video endpoint
    api.post("process-video") { req async throws -> ProcessVideoResponse in
        let request = try req.content.decode(ProcessVideoRequest.self)

        // Validate video path exists
        let fileManager = FileManager.default
        guard fileManager.fileExists(atPath: request.videoPath) else {
            throw Abort(.badRequest, reason: "Video file not found: \(request.videoPath)")
        }

        // Enqueue job in shared queue
        let job = await JobQueueManager.shared.enqueue(
            videoPath: request.videoPath,
            userId: request.userId,
            brandId: request.brandId,
            options: nil
        )

        req.logger.info("Queued job \(job.id) for \(request.videoPath)")

        return ProcessVideoResponse(
            jobId: job.id,
            status: "queued",
            message: "Video queued for processing",
            estimatedDuration: 60
        )
    }

    // Timeline endpoint
    api.get("timeline") { req -> TimelineResponse in
        // Placeholder - would fetch from database
        return TimelineResponse(posts: [], total: 0)
    }

    // Schedule post endpoint
    api.post("schedule-post") { req async throws -> Response in
        // Placeholder for scheduling logic
        return Response(status: .created, body: .init(string: "{\"status\": \"scheduled\"}"))
    }

    // OpenClaw webhook endpoint
    api.post("openclaw", "webhook") { req async throws -> Response in
        let webhook = try req.content.decode(OpenClawWebhookRequest.self)

        req.logger.info("OpenClaw webhook received: \(webhook.event)")

        // Process webhook based on event type
        switch webhook.event {
        case "task_created":
            // Handle new task from OpenClaw
            break
        case "status_request":
            // Agent requesting status update
            break
        default:
            break
        }

        return Response(status: .ok, body: .init(string: "{\"received\": true}"))
    }

    // Service control endpoints
    let services = api.grouped("services")

    services.get(":service", "status") { req -> ServiceStatusResponse in
        guard let serviceName = req.parameters.get("service") else {
            throw Abort(.badRequest)
        }

        // Placeholder - would check actual service status
        return ServiceStatusResponse(service: serviceName, status: "unknown")
    }

    services.post(":service", "restart") { req async throws -> ServiceStatusResponse in
        guard let serviceName = req.parameters.get("service") else {
            throw Abort(.badRequest)
        }

        req.logger.info("Restart requested for service: \(serviceName)")

        // Placeholder - would actually restart the service
        return ServiceStatusResponse(service: serviceName, status: "restarting")
    }

    // Jobs endpoints
    let jobs = api.grouped("jobs")

    jobs.get { req async -> [JobListItem] in
        let allJobs = await JobQueueManager.shared.getAllJobs(limit: 50)
        return allJobs.map { job in
            JobListItem(
                jobId: job.id,
                status: job.status,
                videoPath: job.video_path,
                createdAt: job.created_at
            )
        }
    }

    jobs.get(":jobId") { req async throws -> JobListItem in
        guard let jobId = req.parameters.get("jobId") else {
            throw Abort(.badRequest)
        }

        if let job = await JobQueueManager.shared.getJob(id: jobId) {
            return JobListItem(
                jobId: job.id,
                status: job.status,
                videoPath: job.video_path,
                createdAt: job.created_at
            )
        }

        return JobListItem(jobId: jobId, status: "not_found", videoPath: nil, createdAt: nil)
    }

    jobs.delete(":jobId") { req async throws -> JobListItem in
        guard let jobId = req.parameters.get("jobId") else {
            throw Abort(.badRequest)
        }

        // Note: Would need to implement cancel in JobQueueManager
        return JobListItem(jobId: jobId, status: "cancelled", videoPath: nil, createdAt: nil)
    }
}

// MARK: - Application Setup

func configure(_ app: Application, config: ServerConfig) throws {
    // Server configuration
    app.http.server.configuration.hostname = config.host
    app.http.server.configuration.port = config.port

    // Increase body size limit for video uploads
    app.routes.defaultMaxBodySize = "100mb"

    // CORS for local development
    let corsConfiguration = CORSMiddleware.Configuration(
        allowedOrigin: .all,
        allowedMethods: [.GET, .POST, .PUT, .DELETE, .OPTIONS],
        allowedHeaders: [.accept, .authorization, .contentType, .origin, .xRequestedWith, "X-OpenClaw-Key"]
    )
    app.middleware.use(CORSMiddleware(configuration: corsConfiguration))

    // Register routes
    try routes(app, config: config)
}

// MARK: - Main Entry Point

@main
struct VFMAPIServer {
    static func main() async throws {
        let config = ServerConfig.load()

        print("""

        ╔═══════════════════════════════════════════════╗
        ║     Social Scout Pro - API Server           ║
        ╠═══════════════════════════════════════════════╣
        ║  Profile: \(config.profile.padding(toLength: 35, withPad: " ", startingAt: 0)) ║
        ║  Host:    \(config.host.padding(toLength: 35, withPad: " ", startingAt: 0)) ║
        ║  Port:    \(String(config.port).padding(toLength: 35, withPad: " ", startingAt: 0)) ║
        ╚═══════════════════════════════════════════════╝

        """)

        var env = try Environment.detect()
        try LoggingSystem.bootstrap(from: &env)

        let app = try await Application.make(env)
        defer { Task { try? await app.asyncShutdown() } }

        try configure(app, config: config)
        try await app.execute()
    }
}
