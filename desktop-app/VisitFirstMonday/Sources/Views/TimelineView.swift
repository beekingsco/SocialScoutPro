import SwiftUI

struct TimelineView: View {
    @EnvironmentObject var appState: AppState

    @State private var scheduledPosts: [ScheduledPost] = []
    @State private var selectedDate = Date()
    @State private var viewMode: ViewMode = .week
    @State private var isLoading = false
    @State private var showingScheduleSheet = false
    @State private var selectedPost: ScheduledPost?

    enum ViewMode: String, CaseIterable {
        case day = "Day"
        case week = "Week"
        case month = "Month"
    }

    var body: some View {
        VStack(spacing: 0) {
            // Header
            header

            Divider()

            // Calendar / Timeline
            HStack(spacing: 0) {
                // Main timeline
                timelineContent

                Divider()

                // Side panel - Post details or quick schedule
                sidePanel
                    .frame(width: 300)
            }
        }
        .background(Color(.textBackgroundColor))
        .sheet(isPresented: $showingScheduleSheet) {
            SchedulePostSheet(post: selectedPost) { newPost in
                if let index = scheduledPosts.firstIndex(where: { $0.id == newPost.id }) {
                    scheduledPosts[index] = newPost
                } else {
                    scheduledPosts.append(newPost)
                }
            }
        }
    }

    // MARK: - Header

    private var header: some View {
        HStack {
            VStack(alignment: .leading, spacing: 4) {
                Text("Content Timeline")
                    .font(.largeTitle.bold())

                Text("Schedule and manage your posts")
                    .foregroundColor(.secondary)
            }

            Spacer()

            // View mode picker
            Picker("View", selection: $viewMode) {
                ForEach(ViewMode.allCases, id: \.self) { mode in
                    Text(mode.rawValue).tag(mode)
                }
            }
            .pickerStyle(.segmented)
            .frame(width: 200)

            // Date navigation
            HStack(spacing: 8) {
                Button {
                    navigateDate(by: -1)
                } label: {
                    Image(systemName: "chevron.left")
                }

                Button("Today") {
                    selectedDate = Date()
                }

                Button {
                    navigateDate(by: 1)
                } label: {
                    Image(systemName: "chevron.right")
                }
            }

            Button {
                showingScheduleSheet = true
                selectedPost = nil
            } label: {
                Label("Schedule Post", systemImage: "plus")
            }
            .buttonStyle(.borderedProminent)
        }
        .padding(24)
    }

    // MARK: - Timeline Content

    private var timelineContent: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 0) {
                // Date header
                Text(dateRangeText)
                    .font(.headline)
                    .padding(.horizontal, 24)
                    .padding(.vertical, 12)

                // Timeline grid
                switch viewMode {
                case .day:
                    dayView
                case .week:
                    weekView
                case .month:
                    monthView
                }
            }
        }
    }

    private var dayView: some View {
        VStack(spacing: 0) {
            ForEach(0..<24, id: \.self) { hour in
                HStack(alignment: .top, spacing: 0) {
                    // Time label
                    Text(formatHour(hour))
                        .font(.caption)
                        .foregroundColor(.secondary)
                        .frame(width: 60, alignment: .trailing)
                        .padding(.trailing, 8)

                    // Time slot
                    ZStack(alignment: .topLeading) {
                        Rectangle()
                            .fill(Color.gray.opacity(0.1))
                            .frame(height: 60)

                        // Posts in this hour
                        let hourPosts = postsForHour(hour, on: selectedDate)
                        ForEach(hourPosts) { post in
                            PostBlock(post: post) {
                                selectedPost = post
                                showingScheduleSheet = true
                            }
                        }
                    }
                }
            }
        }
        .padding(.horizontal, 24)
    }

    private var weekView: some View {
        VStack(spacing: 0) {
            // Day headers
            HStack(spacing: 0) {
                Text("")
                    .frame(width: 60)

                ForEach(weekDays, id: \.self) { date in
                    VStack(spacing: 4) {
                        Text(dayOfWeek(date))
                            .font(.caption)
                            .foregroundColor(.secondary)

                        Text("\(Calendar.current.component(.day, from: date))")
                            .font(.title3.bold())
                            .foregroundColor(Calendar.current.isDateInToday(date) ? .accentColor : .primary)
                    }
                    .frame(maxWidth: .infinity)
                    .padding(.vertical, 8)
                    .background(Calendar.current.isDateInToday(date) ? Color.accentColor.opacity(0.1) : Color.clear)
                }
            }
            .padding(.horizontal, 24)

            Divider()

            // Week grid
            ScrollView {
                HStack(alignment: .top, spacing: 0) {
                    // Hour labels
                    VStack(spacing: 0) {
                        ForEach([8, 10, 12, 14, 16, 18, 20], id: \.self) { hour in
                            Text(formatHour(hour))
                                .font(.caption)
                                .foregroundColor(.secondary)
                                .frame(width: 60, height: 80, alignment: .topTrailing)
                                .padding(.trailing, 8)
                        }
                    }

                    // Day columns
                    ForEach(weekDays, id: \.self) { date in
                        VStack(spacing: 4) {
                            let dayPosts = postsForDay(date)
                            ForEach(dayPosts) { post in
                                CompactPostBlock(post: post) {
                                    selectedPost = post
                                    showingScheduleSheet = true
                                }
                            }

                            Spacer()
                        }
                        .frame(maxWidth: .infinity)
                        .frame(minHeight: 500)
                        .background(Color.gray.opacity(0.05))
                        .border(Color.gray.opacity(0.2), width: 0.5)
                    }
                }
                .padding(.horizontal, 24)
            }
        }
    }

    private var monthView: some View {
        LazyVGrid(columns: Array(repeating: GridItem(.flexible()), count: 7), spacing: 1) {
            // Day headers
            ForEach(["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"], id: \.self) { day in
                Text(day)
                    .font(.caption.bold())
                    .foregroundColor(.secondary)
                    .frame(maxWidth: .infinity)
                    .padding(.vertical, 8)
            }

            // Calendar days
            ForEach(monthDays, id: \.self) { date in
                MonthDayCell(
                    date: date,
                    posts: postsForDay(date),
                    isCurrentMonth: Calendar.current.isDate(date, equalTo: selectedDate, toGranularity: .month)
                ) {
                    selectedDate = date
                    viewMode = .day
                }
            }
        }
        .padding(24)
    }

    // MARK: - Side Panel

    private var sidePanel: some View {
        VStack(alignment: .leading, spacing: 16) {
            Text("Quick Actions")
                .font(.headline)
                .padding(.horizontal)
                .padding(.top)

            // Platform filters
            VStack(alignment: .leading, spacing: 8) {
                Text("Platforms")
                    .font(.subheadline)
                    .foregroundColor(.secondary)

                ForEach(SocialPlatform.allCases, id: \.self) { platform in
                    HStack {
                        Image(systemName: platform.iconName)
                            .foregroundColor(platform.color)

                        Text(platform.displayName)

                        Spacer()

                        let count = scheduledPosts.filter { $0.platform == platform }.count
                        Text("\(count)")
                            .foregroundColor(.secondary)
                    }
                    .padding(.vertical, 4)
                }
            }
            .padding(.horizontal)

            Divider()

            // Upcoming posts
            VStack(alignment: .leading, spacing: 8) {
                Text("Next Up")
                    .font(.subheadline)
                    .foregroundColor(.secondary)

                let upcoming = scheduledPosts
                    .filter { $0.scheduledTime > Date() }
                    .sorted { $0.scheduledTime < $1.scheduledTime }
                    .prefix(3)

                ForEach(Array(upcoming)) { post in
                    VStack(alignment: .leading, spacing: 4) {
                        HStack {
                            Image(systemName: post.platform.iconName)
                                .font(.caption)
                                .foregroundColor(post.platform.color)

                            Text(post.scheduledTime.formatted(date: .abbreviated, time: .shortened))
                                .font(.caption)
                                .foregroundColor(.secondary)
                        }

                        Text(post.caption.prefix(50) + "...")
                            .font(.caption)
                            .lineLimit(2)
                    }
                    .padding(8)
                    .background(Color(.windowBackgroundColor))
                    .cornerRadius(8)
                }
            }
            .padding(.horizontal)

            Spacer()
        }
        .background(Color(.windowBackgroundColor).opacity(0.5))
    }

    // MARK: - Helper Views

    struct PostBlock: View {
        let post: ScheduledPost
        let onTap: () -> Void

        var body: some View {
            HStack(spacing: 8) {
                Rectangle()
                    .fill(post.platform.color)
                    .frame(width: 4)

                VStack(alignment: .leading, spacing: 2) {
                    Text(post.scheduledTime.formatted(date: .omitted, time: .shortened))
                        .font(.caption2)
                        .foregroundColor(.secondary)

                    Text(post.caption.prefix(30) + "...")
                        .font(.caption)
                        .lineLimit(1)
                }

                Spacer()

                Image(systemName: post.platform.iconName)
                    .font(.caption)
                    .foregroundColor(post.platform.color)
            }
            .padding(8)
            .background(post.platform.color.opacity(0.1))
            .cornerRadius(6)
            .onTapGesture {
                onTap()
            }
        }
    }

    struct CompactPostBlock: View {
        let post: ScheduledPost
        let onTap: () -> Void

        var body: some View {
            HStack(spacing: 4) {
                Image(systemName: post.platform.iconName)
                    .font(.caption2)
                    .foregroundColor(post.platform.color)

                Text(post.scheduledTime.formatted(date: .omitted, time: .shortened))
                    .font(.caption2)
            }
            .padding(.horizontal, 6)
            .padding(.vertical, 4)
            .background(post.platform.color.opacity(0.2))
            .cornerRadius(4)
            .onTapGesture {
                onTap()
            }
        }
    }

    struct MonthDayCell: View {
        let date: Date
        let posts: [ScheduledPost]
        let isCurrentMonth: Bool
        let onTap: () -> Void

        var body: some View {
            VStack(spacing: 4) {
                Text("\(Calendar.current.component(.day, from: date))")
                    .font(.caption)
                    .foregroundColor(isCurrentMonth ? .primary : .secondary.opacity(0.5))

                if !posts.isEmpty {
                    HStack(spacing: 2) {
                        ForEach(posts.prefix(3)) { post in
                            Circle()
                                .fill(post.platform.color)
                                .frame(width: 6, height: 6)
                        }
                    }
                }

                Spacer()
            }
            .frame(maxWidth: .infinity)
            .frame(height: 60)
            .background(Calendar.current.isDateInToday(date) ? Color.accentColor.opacity(0.1) : Color(.windowBackgroundColor))
            .onTapGesture {
                onTap()
            }
        }
    }

    // MARK: - Helpers

    private var dateRangeText: String {
        let formatter = DateFormatter()
        formatter.dateFormat = "MMMM yyyy"
        return formatter.string(from: selectedDate)
    }

    private var weekDays: [Date] {
        let calendar = Calendar.current
        let startOfWeek = calendar.date(from: calendar.dateComponents([.yearForWeekOfYear, .weekOfYear], from: selectedDate))!
        return (0..<7).compactMap { calendar.date(byAdding: .day, value: $0, to: startOfWeek) }
    }

    private var monthDays: [Date] {
        let calendar = Calendar.current
        let startOfMonth = calendar.date(from: calendar.dateComponents([.year, .month], from: selectedDate))!
        let startWeekday = calendar.component(.weekday, from: startOfMonth)

        var days: [Date] = []

        // Previous month padding
        for i in (1..<startWeekday).reversed() {
            if let date = calendar.date(byAdding: .day, value: -i, to: startOfMonth) {
                days.append(date)
            }
        }

        // Current month
        let range = calendar.range(of: .day, in: .month, for: selectedDate)!
        for day in range {
            if let date = calendar.date(byAdding: .day, value: day - 1, to: startOfMonth) {
                days.append(date)
            }
        }

        // Next month padding (to complete grid)
        while days.count < 42 {
            if let date = calendar.date(byAdding: .day, value: 1, to: days.last!) {
                days.append(date)
            }
        }

        return days
    }

    private func navigateDate(by value: Int) {
        let calendar = Calendar.current
        let component: Calendar.Component = viewMode == .month ? .month : (viewMode == .week ? .weekOfYear : .day)
        if let newDate = calendar.date(byAdding: component, value: value, to: selectedDate) {
            selectedDate = newDate
        }
    }

    private func formatHour(_ hour: Int) -> String {
        let formatter = DateFormatter()
        formatter.dateFormat = "h a"
        let date = Calendar.current.date(bySettingHour: hour, minute: 0, second: 0, of: Date())!
        return formatter.string(from: date)
    }

    private func dayOfWeek(_ date: Date) -> String {
        let formatter = DateFormatter()
        formatter.dateFormat = "EEE"
        return formatter.string(from: date)
    }

    private func postsForDay(_ date: Date) -> [ScheduledPost] {
        scheduledPosts.filter { Calendar.current.isDate($0.scheduledTime, inSameDayAs: date) }
    }

    private func postsForHour(_ hour: Int, on date: Date) -> [ScheduledPost] {
        postsForDay(date).filter { Calendar.current.component(.hour, from: $0.scheduledTime) == hour }
    }
}

// MARK: - Schedule Post Sheet

struct SchedulePostSheet: View {
    @Environment(\.dismiss) var dismiss

    let post: ScheduledPost?
    let onSave: (ScheduledPost) -> Void

    @State private var platform: SocialPlatform = .instagram
    @State private var scheduledTime = Date()
    @State private var caption = ""
    @State private var hashtags = ""

    var body: some View {
        VStack(spacing: 0) {
            // Header
            HStack {
                Button("Cancel") {
                    dismiss()
                }

                Spacer()

                Text(post == nil ? "Schedule Post" : "Edit Post")
                    .font(.headline)

                Spacer()

                Button("Save") {
                    save()
                }
                .buttonStyle(.borderedProminent)
            }
            .padding()

            Divider()

            // Form
            Form {
                Picker("Platform", selection: $platform) {
                    ForEach(SocialPlatform.allCases, id: \.self) { p in
                        Label(p.displayName, systemImage: p.iconName)
                            .tag(p)
                    }
                }

                DatePicker("Schedule Time", selection: $scheduledTime, in: Date()...)

                Section("Caption") {
                    TextEditor(text: $caption)
                        .frame(height: 100)
                }

                Section("Hashtags") {
                    TextField("#firstmonday #handmade", text: $hashtags)
                }
            }
            .padding()
        }
        .frame(width: 500, height: 450)
        .onAppear {
            if let post = post {
                platform = post.platform
                scheduledTime = post.scheduledTime
                caption = post.caption
                hashtags = post.hashtags
            }
        }
    }

    private func save() {
        let newPost = ScheduledPost(
            id: post?.id ?? UUID().uuidString,
            clipId: post?.clipId ?? "",
            platform: platform,
            scheduledTime: scheduledTime,
            caption: caption,
            hashtags: hashtags,
            status: .scheduled,
            publishedUrl: nil,
            createdAt: post?.createdAt ?? Date()
        )

        onSave(newPost)
        dismiss()
    }
}


