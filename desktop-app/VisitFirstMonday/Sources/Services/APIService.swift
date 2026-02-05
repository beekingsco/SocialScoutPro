import Foundation

// MARK: - API Service

class APIService {
    @AppStorage("apiEndpoint") private var baseURL = "http://localhost:3000"

    private let decoder: JSONDecoder = {
        let decoder = JSONDecoder()
        decoder.dateDecodingStrategy = .iso8601
        return decoder
    }()

    private let encoder: JSONEncoder = {
        let encoder = JSONEncoder()
        encoder.dateEncodingStrategy = .iso8601
        return encoder
    }()

    private var authToken: String? {
        Keychain(service: "com.visitfirstmonday.app")["auth_token"]
    }

    // MARK: - Generic Request

    private func request<T: Decodable>(
        method: String,
        path: String,
        body: Encodable? = nil
    ) async throws -> T {
        guard let url = URL(string: "\(baseURL)\(path)") else {
            throw APIError.invalidURL
        }

        var request = URLRequest(url: url)
        request.httpMethod = method
        request.setValue("application/json", forHTTPHeaderField: "Content-Type")

        if let token = authToken {
            request.setValue("Bearer \(token)", forHTTPHeaderField: "Authorization")
        }

        if let body = body {
            request.httpBody = try encoder.encode(body)
        }

        let (data, response) = try await URLSession.shared.data(for: request)

        guard let httpResponse = response as? HTTPURLResponse else {
            throw APIError.invalidResponse
        }

        guard 200...299 ~= httpResponse.statusCode else {
            if let errorResponse = try? decoder.decode(ErrorResponse.self, from: data) {
                throw APIError.serverError(errorResponse.message)
            }
            throw APIError.httpError(httpResponse.statusCode)
        }

        return try decoder.decode(T.self, from: data)
    }

    // MARK: - Auth Endpoints

    func signIn(email: String, password: String) async throws -> AuthResponse {
        struct SignInRequest: Encodable {
            let email: String
            let password: String
        }

        return try await request(
            method: "POST",
            path: "/api/auth/signin",
            body: SignInRequest(email: email, password: password)
        )
    }

    func signUp(email: String, password: String, businessName: String) async throws -> SignUpResponse {
        struct SignUpRequest: Encodable {
            let email: String
            let password: String
            let businessName: String
        }

        return try await request(
            method: "POST",
            path: "/api/auth/signup",
            body: SignUpRequest(email: email, password: password, businessName: businessName)
        )
    }

    func validateSession(token: String) async throws -> User {
        return try await request(method: "GET", path: "/api/auth/me")
    }

    // MARK: - Brand Endpoints

    func getBrand(id: String) async throws -> Brand {
        return try await request(method: "GET", path: "/api/brands/\(id)")
    }

    func createBrand(_ brand: Brand) async throws -> Brand {
        return try await request(method: "POST", path: "/api/brands", body: brand)
    }

    func updateBrand(_ brand: Brand) async throws -> Brand {
        return try await request(method: "PUT", path: "/api/brands/\(brand.id)", body: brand)
    }

    // MARK: - Video Endpoints

    func getProjects() async throws -> [VideoProject] {
        return try await request(method: "GET", path: "/api/projects")
    }

    func getProject(id: String) async throws -> VideoProject {
        return try await request(method: "GET", path: "/api/projects/\(id)")
    }

    func processVideo(path: String, options: [String: Any]? = nil) async throws -> ProcessVideoResponse {
        struct ProcessRequest: Encodable {
            let videoPath: String
            let options: [String: String]?
        }

        let opts = options?.compactMapValues { "\($0)" }

        return try await request(
            method: "POST",
            path: "/api/process-video",
            body: ProcessRequest(videoPath: path, options: opts)
        )
    }

    // MARK: - Timeline Endpoints

    func getTimeline() async throws -> [ScheduledPost] {
        struct TimelineResponse: Decodable {
            let posts: [ScheduledPost]
        }

        let response: TimelineResponse = try await request(method: "GET", path: "/api/timeline")
        return response.posts
    }

    func schedulePost(_ post: ScheduledPost) async throws -> ScheduledPost {
        return try await request(method: "POST", path: "/api/schedule-post", body: post)
    }

    func updatePost(_ post: ScheduledPost) async throws -> ScheduledPost {
        return try await request(method: "PUT", path: "/api/posts/\(post.id)", body: post)
    }

    func deletePost(id: String) async throws {
        let _: EmptyResponse = try await request(method: "DELETE", path: "/api/posts/\(id)")
    }

    // MARK: - Health Check

    func healthCheck() async throws -> Bool {
        struct HealthResponse: Decodable {
            let status: String
        }

        let response: HealthResponse = try await request(method: "GET", path: "/health")
        return response.status == "healthy"
    }
}

// MARK: - Supporting Types

struct ErrorResponse: Decodable {
    let error: Bool
    let message: String
}

struct EmptyResponse: Decodable {}

enum APIError: LocalizedError {
    case invalidURL
    case invalidResponse
    case httpError(Int)
    case serverError(String)
    case decodingError

    var errorDescription: String? {
        switch self {
        case .invalidURL:
            return "Invalid URL"
        case .invalidResponse:
            return "Invalid response from server"
        case .httpError(let code):
            return "HTTP error: \(code)"
        case .serverError(let message):
            return message
        case .decodingError:
            return "Failed to decode response"
        }
    }
}

// Import for Keychain and AppStorage
import KeychainAccess
import SwiftUI
