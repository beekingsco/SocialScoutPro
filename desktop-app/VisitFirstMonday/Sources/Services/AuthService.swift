import Foundation
import KeychainAccess

// MARK: - Auth Service

class AuthService {
    private let keychain = Keychain(service: "com.visitfirstmonday.app")
    private let apiService = APIService()

    private let tokenKey = "auth_token"
    private let userIdKey = "user_id"

    struct StoredCredentials {
        let token: String
        let userId: String
    }

    // MARK: - Credential Management

    func getStoredCredentials() -> StoredCredentials? {
        guard let token = keychain[tokenKey],
              let userId = keychain[userIdKey] else {
            return nil
        }
        return StoredCredentials(token: token, userId: userId)
    }

    func storeCredentials(token: String, userId: String) {
        keychain[tokenKey] = token
        keychain[userIdKey] = userId
    }

    func clearCredentials() {
        try? keychain.remove(tokenKey)
        try? keychain.remove(userIdKey)
    }

    // MARK: - Authentication

    func signIn(email: String, password: String) async throws -> AuthResponse {
        let response = try await apiService.signIn(email: email, password: password)

        // Store credentials
        storeCredentials(token: response.token, userId: response.user.id)

        return response
    }

    func signUp(email: String, password: String, businessName: String) async throws -> String {
        let response = try await apiService.signUp(
            email: email,
            password: password,
            businessName: businessName
        )

        return response.checkoutUrl
    }

    // MARK: - Password Hashing (Client-side pre-hash)

    func hashPassword(_ password: String) -> String {
        // Note: Real hashing happens server-side with bcrypt
        // This is just for secure transmission
        guard let data = password.data(using: .utf8) else { return password }

        var hash = [UInt8](repeating: 0, count: Int(CC_SHA256_DIGEST_LENGTH))
        data.withUnsafeBytes {
            _ = CC_SHA256($0.baseAddress, CC_LONG(data.count), &hash)
        }

        return hash.map { String(format: "%02x", $0) }.joined()
    }
}

// CommonCrypto import for SHA256
import CommonCrypto
