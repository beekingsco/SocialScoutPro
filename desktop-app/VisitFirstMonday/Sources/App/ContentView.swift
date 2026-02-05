import SwiftUI

struct ContentView: View {
    @EnvironmentObject var appState: AppState

    var body: some View {
        Group {
            if appState.isLoading {
                LoadingView()
            } else if appState.isAuthenticated {
                if appState.currentBrand == nil {
                    BrandSetupView()
                } else {
                    MainDashboardView()
                }
            } else {
                AuthView()
            }
        }
        .animation(.easeInOut, value: appState.isAuthenticated)
    }
}

// MARK: - Loading View

struct LoadingView: View {
    var body: some View {
        VStack(spacing: 20) {
            ProgressView()
                .scaleEffect(1.5)

            Text("Loading...")
                .font(.headline)
                .foregroundColor(.secondary)
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity)
        .background(Color(.windowBackgroundColor))
    }
}

// MARK: - Settings View

struct SettingsView: View {
    @EnvironmentObject var appState: AppState
    @AppStorage("apiEndpoint") private var apiEndpoint = "http://localhost:3000"
    @AppStorage("autoProcessVideos") private var autoProcessVideos = true

    var body: some View {
        TabView {
            // General Settings
            Form {
                Section("API Configuration") {
                    TextField("API Endpoint", text: $apiEndpoint)
                        .textFieldStyle(.roundedBorder)
                }

                Section("Processing") {
                    Toggle("Auto-process uploaded videos", isOn: $autoProcessVideos)
                }
            }
            .padding()
            .tabItem {
                Label("General", systemImage: "gear")
            }

            // Account Settings
            Form {
                if let user = appState.currentUser {
                    Section("Account") {
                        LabeledContent("Email", value: user.email)
                        LabeledContent("Member Since", value: user.createdAt.formatted(date: .abbreviated, time: .omitted))
                    }

                    Section("Subscription") {
                        LabeledContent("Plan", value: "Professional")
                        LabeledContent("Status", value: "Active")

                        Button("Manage Subscription") {
                            // Open Stripe billing portal
                        }
                    }
                } else {
                    Text("Not signed in")
                        .foregroundColor(.secondary)
                }
            }
            .padding()
            .tabItem {
                Label("Account", systemImage: "person.circle")
            }
        }
        .frame(width: 450, height: 300)
    }
}


