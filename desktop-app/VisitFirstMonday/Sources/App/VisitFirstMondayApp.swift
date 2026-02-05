import SwiftUI

@main
struct VisitFirstMondayApp: App {
    @StateObject private var appState = AppState()

    var body: some Scene {
        WindowGroup {
            ContentView()
                .environmentObject(appState)
                .frame(minWidth: 1200, minHeight: 800)
        }
        .windowStyle(.hiddenTitleBar)
        .commands {
            CommandGroup(replacing: .newItem) { }

            CommandMenu("Account") {
                Button("Sign Out") {
                    appState.signOut()
                }
                .keyboardShortcut("O", modifiers: [.command, .shift])
                .disabled(!appState.isAuthenticated)
            }
        }

        Settings {
            SettingsView()
                .environmentObject(appState)
        }
    }
}

// MARK: - App State

@MainActor
class AppState: ObservableObject {
    @Published var isAuthenticated = false
    @Published var currentUser: User?
    @Published var currentBrand: Brand?
    @Published var isLoading = false
    @Published var errorMessage: String?

    private let authService = AuthService()
    private let apiService = APIService()

    init() {
        // Check for stored credentials
        Task {
            await checkStoredAuth()
        }
    }

    func checkStoredAuth() async {
        if let credentials = authService.getStoredCredentials() {
            isLoading = true
            do {
                let user = try await apiService.validateSession(token: credentials.token)
                self.currentUser = user
                self.isAuthenticated = true

                // Load brand if user has one
                if let brandId = user.brandId {
                    self.currentBrand = try await apiService.getBrand(id: brandId)
                }
            } catch {
                // Credentials invalid, clear them
                authService.clearCredentials()
            }
            isLoading = false
        }
    }

    func signIn(email: String, password: String) async throws {
        isLoading = true
        defer { isLoading = false }

        let response = try await authService.signIn(email: email, password: password)
        self.currentUser = response.user
        self.currentBrand = response.brand
        self.isAuthenticated = true
    }

    func signUp(email: String, password: String, businessName: String) async throws -> String {
        isLoading = true
        defer { isLoading = false }

        // Returns Stripe checkout URL
        return try await authService.signUp(email: email, password: password, businessName: businessName)
    }

    func signOut() {
        authService.clearCredentials()
        currentUser = nil
        currentBrand = nil
        isAuthenticated = false
    }

    func updateBrand(_ brand: Brand) async throws {
        isLoading = true
        defer { isLoading = false }

        let updated = try await apiService.updateBrand(brand)
        self.currentBrand = updated
    }
}
