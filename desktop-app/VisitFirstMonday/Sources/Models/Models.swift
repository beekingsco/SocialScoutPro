import Foundation
import SwiftUI

// MARK: - User

struct User: Codable, Identifiable {
    let id: String
    let email: String
    let businessName: String
    let brandId: String?
    let stripeCustomerId: String?
    let createdAt: Date
    let updatedAt: Date

    enum CodingKeys: String, CodingKey {
        case id, email, businessName, brandId, stripeCustomerId, createdAt, updatedAt
    }
}

// MARK: - Brand

struct Brand: Codable, Identifiable {
    var id: String
    var userId: String
    var businessName: String
    var businessType: String
    var description: String
    var primaryColor: String  // Hex color
    var secondaryColor: String
    var fontFamily: String
    var logoPath: String?
    var socialHandles: SocialHandles
    var createdAt: Date
    var updatedAt: Date

    var primaryUIColor: Color {
        Color(hex: primaryColor) ?? .blue
    }

    var secondaryUIColor: Color {
        Color(hex: secondaryColor) ?? .white
    }
}

struct SocialHandles: Codable {
    var instagram: String?
    var tiktok: String?
    var facebook: String?
    var twitter: String?
    var youtube: String?
}

// MARK: - Video Project

struct VideoProject: Codable, Identifiable {
    let id: String
    let userId: String
    let brandId: String
    let originalFileName: String
    let originalPath: String
    let status: VideoStatus
    let metadata: VideoMetadata?
    let clips: [VideoClip]
    let createdAt: Date
    let updatedAt: Date
}

enum VideoStatus: String, Codable {
    case uploading
    case queued
    case processing
    case completed
    case failed
}

struct VideoMetadata: Codable {
    let duration: Double
    let width: Int
    let height: Int
    let fps: Double
    let codec: String
}

struct VideoClip: Codable, Identifiable {
    let id: String
    let projectId: String
    let title: String
    let description: String
    let hook: String
    let startTime: Double
    let endTime: Double
    let outputPath: String?
    let thumbnailPath: String?
    let platforms: [String]
    let status: ClipStatus
}

enum ClipStatus: String, Codable {
    case pending
    case rendering
    case completed
    case failed
}

// MARK: - Scheduled Post

struct ScheduledPost: Codable, Identifiable {
    var id: String
    var clipId: String
    var platform: SocialPlatform
    var scheduledTime: Date
    var caption: String
    var hashtags: String
    var status: PostStatus
    var publishedUrl: String?
    var createdAt: Date
}

enum SocialPlatform: String, Codable, CaseIterable {
    case instagram = "instagram"
    case tiktok = "tiktok"
    case facebook = "facebook"
    case twitter = "twitter"
    case youtube = "youtube"

    var displayName: String {
        switch self {
        case .instagram: return "Instagram"
        case .tiktok: return "TikTok"
        case .facebook: return "Facebook"
        case .twitter: return "X (Twitter)"
        case .youtube: return "YouTube"
        }
    }

    var iconName: String {
        switch self {
        case .instagram: return "camera.circle.fill"
        case .tiktok: return "music.note"
        case .facebook: return "person.2.circle.fill"
        case .twitter: return "bubble.left.circle.fill"
        case .youtube: return "play.rectangle.fill"
        }
    }

    var color: Color {
        switch self {
        case .instagram: return Color(red: 0.88, green: 0.19, blue: 0.42)
        case .tiktok: return .black
        case .facebook: return Color(red: 0.23, green: 0.35, blue: 0.60)
        case .twitter: return .black
        case .youtube: return .red
        }
    }
}

enum PostStatus: String, Codable {
    case scheduled
    case publishing
    case published
    case failed
    case cancelled
}

// MARK: - API Responses

struct AuthResponse: Codable {
    let user: User
    let brand: Brand?
    let token: String
}

struct SignUpResponse: Codable {
    let checkoutUrl: String
}

struct ProcessVideoResponse: Codable {
    let jobId: String
    let status: String
    let message: String
}

// MARK: - Color Extension

extension Color {
    init?(hex: String) {
        var hexSanitized = hex.trimmingCharacters(in: .whitespacesAndNewlines)
        hexSanitized = hexSanitized.replacingOccurrences(of: "#", with: "")

        var rgb: UInt64 = 0
        guard Scanner(string: hexSanitized).scanHexInt64(&rgb) else { return nil }

        let r = Double((rgb & 0xFF0000) >> 16) / 255.0
        let g = Double((rgb & 0x00FF00) >> 8) / 255.0
        let b = Double(rgb & 0x0000FF) / 255.0

        self.init(red: r, green: g, blue: b)
    }

    func toHex() -> String {
        guard let components = NSColor(self).cgColor.components else { return "#000000" }

        let r = Int(components[0] * 255)
        let g = Int(components[1] * 255)
        let b = Int(components[2] * 255)

        return String(format: "#%02X%02X%02X", r, g, b)
    }
}
