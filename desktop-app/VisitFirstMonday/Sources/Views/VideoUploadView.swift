import SwiftUI
import UniformTypeIdentifiers

struct VideoUploadView: View {
    @EnvironmentObject var appState: AppState

    @State private var isDragging = false
    @State private var selectedFiles: [URL] = []
    @State private var uploadProgress: [URL: Double] = [:]
    @State private var uploadStatus: [URL: UploadState] = [:]
    @State private var errorMessage: String?

    enum UploadState: Equatable {
        case pending
        case uploading
        case processing
        case completed
        case failed(String)
    }

    var body: some View {
        VStack(spacing: 0) {
            // Header
            HStack {
                VStack(alignment: .leading, spacing: 4) {
                    Text("Upload Videos")
                        .font(.largeTitle.bold())

                    Text("Drop videos here to start processing")
                        .foregroundColor(.secondary)
                }

                Spacer()
            }
            .padding(24)

            // Drop zone
            dropZone
                .padding(.horizontal, 24)

            // File list
            if !selectedFiles.isEmpty {
                fileList
            }

            Spacer()
        }
        .background(Color(.textBackgroundColor))
    }

    // MARK: - Drop Zone

    private var dropZone: some View {
        ZStack {
            RoundedRectangle(cornerRadius: 16)
                .strokeBorder(
                    isDragging ? Color.accentColor : Color.gray.opacity(0.3),
                    style: StrokeStyle(lineWidth: 2, dash: [8])
                )
                .background(
                    RoundedRectangle(cornerRadius: 16)
                        .fill(isDragging ? Color.accentColor.opacity(0.1) : Color.clear)
                )

            VStack(spacing: 16) {
                Image(systemName: "arrow.up.doc.fill")
                    .font(.system(size: 48))
                    .foregroundColor(isDragging ? .accentColor : .secondary)

                VStack(spacing: 4) {
                    Text("Drag & Drop Videos Here")
                        .font(.title2.bold())

                    Text("or click to browse")
                        .foregroundColor(.secondary)
                }

                Text("Supported: MP4, MOV, AVI, MKV • Max 2GB")
                    .font(.caption)
                    .foregroundColor(.secondary)

                Button("Choose Files") {
                    selectFiles()
                }
                .buttonStyle(.borderedProminent)
            }
            .padding(40)
        }
        .frame(height: 280)
        .onDrop(of: [.fileURL], isTargeted: $isDragging) { providers in
            handleDrop(providers: providers)
            return true
        }
        .onTapGesture {
            selectFiles()
        }
    }

    // MARK: - File List

    private var fileList: some View {
        VStack(alignment: .leading, spacing: 12) {
            HStack {
                Text("Selected Videos")
                    .font(.headline)

                Spacer()

                Button("Clear All") {
                    selectedFiles.removeAll()
                    uploadProgress.removeAll()
                    uploadStatus.removeAll()
                }
                .buttonStyle(.link)
            }
            .padding(.horizontal, 24)
            .padding(.top, 24)

            ScrollView {
                LazyVStack(spacing: 8) {
                    ForEach(selectedFiles, id: \.self) { url in
                        FileRow(
                            url: url,
                            progress: uploadProgress[url] ?? 0,
                            status: uploadStatus[url] ?? .pending,
                            onRemove: {
                                selectedFiles.removeAll { $0 == url }
                                uploadProgress.removeValue(forKey: url)
                                uploadStatus.removeValue(forKey: url)
                            },
                            onRetry: {
                                uploadFile(url)
                            }
                        )
                    }
                }
                .padding(.horizontal, 24)
            }

            // Upload button
            HStack {
                if let error = errorMessage {
                    Text(error)
                        .foregroundColor(.red)
                        .font(.caption)
                }

                Spacer()

                let pendingCount = selectedFiles.filter { uploadStatus[$0] == nil || uploadStatus[$0] == .some(.pending) }.count

                Button("Upload \(pendingCount) Video\(pendingCount == 1 ? "" : "s")") {
                    uploadAllFiles()
                }
                .buttonStyle(.borderedProminent)
                .disabled(pendingCount == 0)
            }
            .padding(24)
        }
    }

    // MARK: - File Row

    struct FileRow: View {
        let url: URL
        let progress: Double
        let status: UploadState
        let onRemove: () -> Void
        let onRetry: () -> Void

        var body: some View {
            HStack(spacing: 12) {
                // Thumbnail placeholder
                RoundedRectangle(cornerRadius: 8)
                    .fill(Color.gray.opacity(0.2))
                    .frame(width: 80, height: 50)
                    .overlay(
                        Image(systemName: "video.fill")
                            .foregroundColor(.secondary)
                    )

                // File info
                VStack(alignment: .leading, spacing: 4) {
                    Text(url.lastPathComponent)
                        .font(.headline)
                        .lineLimit(1)

                    if let size = fileSize(for: url) {
                        Text(size)
                            .font(.caption)
                            .foregroundColor(.secondary)
                    }
                }

                Spacer()

                // Status / Progress
                statusView
            }
            .padding(12)
            .background(Color(.windowBackgroundColor))
            .cornerRadius(8)
        }

        @ViewBuilder
        private var statusView: some View {
            switch status {
            case .pending:
                Button {
                    onRemove()
                } label: {
                    Image(systemName: "xmark.circle.fill")
                        .foregroundColor(.secondary)
                }
                .buttonStyle(.plain)

            case .uploading:
                HStack(spacing: 8) {
                    ProgressView(value: progress)
                        .frame(width: 100)

                    Text("\(Int(progress * 100))%")
                        .font(.caption)
                        .foregroundColor(.secondary)
                }

            case .processing:
                HStack(spacing: 8) {
                    ProgressView()
                        .scaleEffect(0.7)

                    Text("Processing...")
                        .font(.caption)
                        .foregroundColor(.secondary)
                }

            case .completed:
                HStack(spacing: 4) {
                    Image(systemName: "checkmark.circle.fill")
                        .foregroundColor(.green)

                    Text("Done")
                        .font(.caption)
                        .foregroundColor(.green)
                }

            case .failed(let error):
                HStack(spacing: 8) {
                    Image(systemName: "xmark.circle.fill")
                        .foregroundColor(.red)

                    Text(error)
                        .font(.caption)
                        .foregroundColor(.red)
                        .lineLimit(1)

                    Button("Retry") {
                        onRetry()
                    }
                    .buttonStyle(.link)
                }
            }
        }

        private func fileSize(for url: URL) -> String? {
            guard let attrs = try? FileManager.default.attributesOfItem(atPath: url.path),
                  let size = attrs[.size] as? Int64 else {
                return nil
            }

            let formatter = ByteCountFormatter()
            formatter.countStyle = .file
            return formatter.string(fromByteCount: size)
        }
    }

    // MARK: - Actions

    private func selectFiles() {
        let panel = NSOpenPanel()
        panel.allowedContentTypes = [
            UTType.mpeg4Movie,
            UTType.quickTimeMovie,
            UTType.avi,
            UTType(filenameExtension: "mkv")!
        ]
        panel.allowsMultipleSelection = true
        panel.canChooseDirectories = false

        if panel.runModal() == .OK {
            for url in panel.urls {
                if !selectedFiles.contains(url) {
                    selectedFiles.append(url)
                    uploadStatus[url] = .pending
                }
            }
        }
    }

    private func handleDrop(providers: [NSItemProvider]) {
        for provider in providers {
            provider.loadItem(forTypeIdentifier: UTType.fileURL.identifier, options: nil) { item, error in
                guard let data = item as? Data,
                      let url = URL(dataRepresentation: data, relativeTo: nil) else {
                    return
                }

                // Check if it's a video
                let videoExtensions = ["mp4", "mov", "avi", "mkv", "webm", "m4v"]
                guard videoExtensions.contains(url.pathExtension.lowercased()) else {
                    return
                }

                DispatchQueue.main.async {
                    if !selectedFiles.contains(url) {
                        selectedFiles.append(url)
                        uploadStatus[url] = .pending
                    }
                }
            }
        }
    }

    private func uploadAllFiles() {
        for url in selectedFiles {
            if uploadStatus[url] == .pending {
                uploadFile(url)
            }
        }
    }

    private func uploadFile(_ url: URL) {
        uploadStatus[url] = .uploading
        uploadProgress[url] = 0

        // Copy file to uploads directory
        let uploadsDir = FileManager.default.homeDirectoryForCurrentUser
            .appendingPathComponent("visit-first-monday/data/uploads")

        do {
            try FileManager.default.createDirectory(at: uploadsDir, withIntermediateDirectories: true)

            let destURL = uploadsDir.appendingPathComponent(url.lastPathComponent)

            // Remove existing file if present
            try? FileManager.default.removeItem(at: destURL)

            // Copy file
            try FileManager.default.copyItem(at: url, to: destURL)

            // Simulate progress
            Task {
                for i in 1...10 {
                    try await Task.sleep(nanoseconds: 100_000_000)
                    await MainActor.run {
                        uploadProgress[url] = Double(i) / 10.0
                    }
                }

                await MainActor.run {
                    uploadStatus[url] = .processing
                }

                // Call API to process
                do {
                    let apiService = APIService()
                    let response = try await apiService.processVideo(path: destURL.path)

                    await MainActor.run {
                        uploadStatus[url] = .completed
                    }
                } catch {
                    await MainActor.run {
                        uploadStatus[url] = .failed(error.localizedDescription)
                    }
                }
            }

        } catch {
            uploadStatus[url] = .failed(error.localizedDescription)
        }
    }
}


