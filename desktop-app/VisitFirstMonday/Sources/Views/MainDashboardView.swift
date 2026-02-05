import SwiftUI

struct MainDashboardView: View {
    @EnvironmentObject var appState: AppState
    @State private var selectedTab = 0

    var body: some View {
        NavigationSplitView {
            // Sidebar
            sidebar
        } detail: {
            // Main content
            switch selectedTab {
            case 0:
                DashboardHomeView()
            case 1:
                VideoUploadView()
            case 2:
                TimelineView()
            case 3:
                ClipsLibraryView()
            case 4:
                BrandSettingsView()
            default:
                DashboardHomeView()
            }
        }
        .navigationSplitViewStyle(.balanced)
    }

    private var sidebar: some View {
        VStack(spacing: 0) {
            // Brand header
            if let brand = appState.currentBrand {
                VStack(spacing: 8) {
                    Circle()
                        .fill(brand.primaryUIColor)
                        .frame(width: 60, height: 60)
                        .overlay(
                            Text(String(brand.businessName.prefix(1)))
                                .font(.title)
                                .fontWeight(.bold)
                                .foregroundColor(brand.secondaryUIColor)
                        )

                    Text(brand.businessName)
                        .font(.headline)
                        .lineLimit(1)
                }
                .padding(.vertical, 20)
            }

            Divider()

            // Navigation
            List(selection: $selectedTab) {
                Label("Dashboard", systemImage: "house.fill")
                    .tag(0)

                Label("Upload Video", systemImage: "arrow.up.circle.fill")
                    .tag(1)

                Label("Timeline", systemImage: "calendar")
                    .tag(2)

                Label("Clips Library", systemImage: "film.stack")
                    .tag(3)

                Label("Brand Settings", systemImage: "paintbrush.fill")
                    .tag(4)
            }
            .listStyle(.sidebar)

            Spacer()

            // User info
            Divider()

            if let user = appState.currentUser {
                HStack {
                    Image(systemName: "person.circle.fill")
                        .font(.title2)
                        .foregroundColor(.secondary)

                    VStack(alignment: .leading) {
                        Text(user.email)
                            .font(.caption)
                            .lineLimit(1)
                    }

                    Spacer()

                    Menu {
                        Button("Settings...") {
                            NSApp.sendAction(Selector(("showSettingsWindow:")), to: nil, from: nil)
                        }
                        Divider()
                        Button("Sign Out") {
                            appState.signOut()
                        }
                    } label: {
                        Image(systemName: "ellipsis.circle")
                    }
                    .menuStyle(.borderlessButton)
                }
                .padding()
            }
        }
        .frame(minWidth: 200)
    }
}

// MARK: - Dashboard Home

struct DashboardHomeView: View {
    @EnvironmentObject var appState: AppState
    @State private var recentProjects: [VideoProject] = []
    @State private var upcomingPosts: [ScheduledPost] = []
    @State private var isLoading = true

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 24) {
                // Header
                HStack {
                    VStack(alignment: .leading, spacing: 4) {
                        Text("Welcome back!")
                            .font(.largeTitle.bold())

                        Text("Here's what's happening with your content")
                            .foregroundColor(.secondary)
                    }

                    Spacer()

                    Button {
                        // Refresh
                    } label: {
                        Image(systemName: "arrow.clockwise")
                    }
                }

                // Stats cards
                LazyVGrid(columns: [
                    GridItem(.flexible()),
                    GridItem(.flexible()),
                    GridItem(.flexible()),
                    GridItem(.flexible())
                ], spacing: 16) {
                    StatCard(
                        title: "Videos Processed",
                        value: "12",
                        icon: "video.fill",
                        color: .blue
                    )

                    StatCard(
                        title: "Clips Generated",
                        value: "47",
                        icon: "scissors",
                        color: .purple
                    )

                    StatCard(
                        title: "Scheduled Posts",
                        value: "8",
                        icon: "calendar.badge.clock",
                        color: .orange
                    )

                    StatCard(
                        title: "Published",
                        value: "23",
                        icon: "checkmark.circle.fill",
                        color: .green
                    )
                }

                // Recent activity
                HStack(alignment: .top, spacing: 24) {
                    // Recent projects
                    VStack(alignment: .leading, spacing: 12) {
                        Text("Recent Projects")
                            .font(.headline)

                        if recentProjects.isEmpty {
                            EmptyStateCard(
                                icon: "video.badge.plus",
                                title: "No videos yet",
                                message: "Upload your first video to get started"
                            )
                        } else {
                            ForEach(recentProjects.prefix(5)) { project in
                                ProjectRow(project: project)
                            }
                        }
                    }
                    .frame(maxWidth: .infinity, alignment: .leading)

                    // Upcoming posts
                    VStack(alignment: .leading, spacing: 12) {
                        Text("Upcoming Posts")
                            .font(.headline)

                        if upcomingPosts.isEmpty {
                            EmptyStateCard(
                                icon: "calendar.badge.plus",
                                title: "No scheduled posts",
                                message: "Schedule clips from your timeline"
                            )
                        } else {
                            ForEach(upcomingPosts.prefix(5)) { post in
                                UpcomingPostRow(post: post)
                            }
                        }
                    }
                    .frame(maxWidth: .infinity, alignment: .leading)
                }
            }
            .padding(24)
        }
        .background(Color(.textBackgroundColor))
    }
}

// MARK: - Supporting Views

struct StatCard: View {
    let title: String
    let value: String
    let icon: String
    let color: Color

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            HStack {
                Image(systemName: icon)
                    .font(.title2)
                    .foregroundColor(color)

                Spacer()
            }

            Text(value)
                .font(.system(size: 32, weight: .bold, design: .rounded))

            Text(title)
                .font(.caption)
                .foregroundColor(.secondary)
        }
        .padding()
        .background(Color(.windowBackgroundColor))
        .cornerRadius(12)
    }
}

struct EmptyStateCard: View {
    let icon: String
    let title: String
    let message: String

    var body: some View {
        VStack(spacing: 12) {
            Image(systemName: icon)
                .font(.largeTitle)
                .foregroundColor(.secondary)

            Text(title)
                .font(.headline)

            Text(message)
                .font(.caption)
                .foregroundColor(.secondary)
                .multilineTextAlignment(.center)
        }
        .frame(maxWidth: .infinity)
        .padding(24)
        .background(Color(.windowBackgroundColor))
        .cornerRadius(12)
    }
}

struct ProjectRow: View {
    let project: VideoProject

    var body: some View {
        HStack(spacing: 12) {
            RoundedRectangle(cornerRadius: 8)
                .fill(Color.gray.opacity(0.2))
                .frame(width: 60, height: 40)
                .overlay(
                    Image(systemName: "video.fill")
                        .foregroundColor(.secondary)
                )

            VStack(alignment: .leading, spacing: 2) {
                Text(project.originalFileName)
                    .font(.headline)
                    .lineLimit(1)

                Text("\(project.clips.count) clips • \(project.status.rawValue)")
                    .font(.caption)
                    .foregroundColor(.secondary)
            }

            Spacer()

            statusBadge(for: project.status)
        }
        .padding(12)
        .background(Color(.windowBackgroundColor))
        .cornerRadius(8)
    }

    @ViewBuilder
    private func statusBadge(for status: VideoStatus) -> some View {
        let (color, icon) = statusInfo(for: status)

        HStack(spacing: 4) {
            Image(systemName: icon)
            Text(status.rawValue.capitalized)
        }
        .font(.caption)
        .foregroundColor(color)
        .padding(.horizontal, 8)
        .padding(.vertical, 4)
        .background(color.opacity(0.1))
        .cornerRadius(4)
    }

    private func statusInfo(for status: VideoStatus) -> (Color, String) {
        switch status {
        case .uploading: return (.blue, "arrow.up.circle")
        case .queued: return (.orange, "clock")
        case .processing: return (.purple, "gearshape.2")
        case .completed: return (.green, "checkmark.circle")
        case .failed: return (.red, "xmark.circle")
        }
    }
}

struct UpcomingPostRow: View {
    let post: ScheduledPost

    var body: some View {
        HStack(spacing: 12) {
            Image(systemName: post.platform.iconName)
                .font(.title2)
                .foregroundColor(post.platform.color)
                .frame(width: 40)

            VStack(alignment: .leading, spacing: 2) {
                Text(post.caption.prefix(50) + (post.caption.count > 50 ? "..." : ""))
                    .font(.headline)
                    .lineLimit(1)

                Text(post.scheduledTime.formatted(date: .abbreviated, time: .shortened))
                    .font(.caption)
                    .foregroundColor(.secondary)
            }

            Spacer()
        }
        .padding(12)
        .background(Color(.windowBackgroundColor))
        .cornerRadius(8)
    }
}

// MARK: - Placeholder Views

struct ClipsLibraryView: View {
    var body: some View {
        VStack {
            Text("Clips Library")
                .font(.largeTitle.bold())
            Text("Coming soon...")
                .foregroundColor(.secondary)
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity)
        .background(Color(.textBackgroundColor))
    }
}

struct BrandSettingsView: View {
    @EnvironmentObject var appState: AppState

    var body: some View {
        ScrollView {
            if let brand = appState.currentBrand {
                BrandSetupView()
            } else {
                Text("No brand configured")
            }
        }
        .background(Color(.textBackgroundColor))
    }
}


