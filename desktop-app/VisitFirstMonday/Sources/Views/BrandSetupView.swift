import SwiftUI
import UniformTypeIdentifiers

struct BrandSetupView: View {
    @EnvironmentObject var appState: AppState

    @State private var businessName = ""
    @State private var businessType = "General Vendor"
    @State private var description = ""
    @State private var primaryColor = Color(red: 0.98, green: 0.42, blue: 0.21)
    @State private var secondaryColor = Color.white
    @State private var fontFamily = "SF Pro"
    @State private var logoPath: String?
    @State private var logoImage: NSImage?

    @State private var instagram = ""
    @State private var tiktok = ""
    @State private var facebook = ""

    @State private var currentStep = 1
    @State private var isLoading = false
    @State private var errorMessage: String?

    let businessTypes = [
        "General Vendor",
        "Antiques & Vintage",
        "Handmade Crafts",
        "Jewelry",
        "Home Decor",
        "Clothing & Accessories",
        "Art & Photography",
        "Food & Beverages",
        "Plants & Garden",
        "Furniture",
        "Collectibles",
        "Other"
    ]

    let fontFamilies = [
        "SF Pro",
        "Helvetica Neue",
        "Georgia",
        "Avenir",
        "Futura",
        "Palatino",
        "Gill Sans",
        "Rockwell"
    ]

    var body: some View {
        VStack(spacing: 0) {
            // Header
            header

            // Progress indicator
            progressIndicator

            // Content
            ScrollView {
                VStack(spacing: 32) {
                    switch currentStep {
                    case 1:
                        step1BusinessInfo
                    case 2:
                        step2Branding
                    case 3:
                        step3Social
                    default:
                        EmptyView()
                    }
                }
                .padding(40)
            }

            // Footer with navigation
            footer
        }
        .background(Color(.windowBackgroundColor))
        .onAppear {
            if let user = appState.currentUser {
                businessName = user.businessName
            }
        }
    }

    // MARK: - Header

    private var header: some View {
        VStack(spacing: 8) {
            Text("Set Up Your Brand")
                .font(.largeTitle.bold())

            Text("Let's personalize your content with your brand identity")
                .foregroundColor(.secondary)
        }
        .padding(.top, 32)
        .padding(.bottom, 16)
    }

    // MARK: - Progress Indicator

    private var progressIndicator: some View {
        HStack(spacing: 8) {
            ForEach(1...3, id: \.self) { step in
                HStack(spacing: 8) {
                    Circle()
                        .fill(step <= currentStep ? Color.accentColor : Color.gray.opacity(0.3))
                        .frame(width: 32, height: 32)
                        .overlay(
                            Text("\(step)")
                                .font(.headline)
                                .foregroundColor(step <= currentStep ? .white : .gray)
                        )

                    if step < 3 {
                        Rectangle()
                            .fill(step < currentStep ? Color.accentColor : Color.gray.opacity(0.3))
                            .frame(width: 60, height: 2)
                    }
                }
            }
        }
        .padding(.vertical, 24)
    }

    // MARK: - Step 1: Business Info

    private var step1BusinessInfo: some View {
        VStack(alignment: .leading, spacing: 24) {
            Text("Business Information")
                .font(.title2.bold())

            VStack(alignment: .leading, spacing: 8) {
                Text("Business Name")
                    .font(.headline)

                TextField("Your Business Name", text: $businessName)
                    .textFieldStyle(.roundedBorder)
                    .font(.title3)
            }

            VStack(alignment: .leading, spacing: 8) {
                Text("Business Type")
                    .font(.headline)

                Picker("Type", selection: $businessType) {
                    ForEach(businessTypes, id: \.self) { type in
                        Text(type).tag(type)
                    }
                }
                .pickerStyle(.menu)
            }

            VStack(alignment: .leading, spacing: 8) {
                Text("Description")
                    .font(.headline)

                Text("Tell customers what makes your business special")
                    .font(.caption)
                    .foregroundColor(.secondary)

                TextEditor(text: $description)
                    .frame(height: 120)
                    .border(Color.gray.opacity(0.3))
                    .font(.body)
            }
        }
        .frame(maxWidth: 600)
    }

    // MARK: - Step 2: Branding

    private var step2Branding: some View {
        VStack(alignment: .leading, spacing: 24) {
            Text("Brand Identity")
                .font(.title2.bold())

            // Logo Upload
            VStack(alignment: .leading, spacing: 8) {
                Text("Logo")
                    .font(.headline)

                HStack(spacing: 20) {
                    ZStack {
                        RoundedRectangle(cornerRadius: 12)
                            .fill(Color.gray.opacity(0.1))
                            .frame(width: 120, height: 120)

                        if let image = logoImage {
                            Image(nsImage: image)
                                .resizable()
                                .scaledToFit()
                                .frame(width: 100, height: 100)
                                .clipShape(RoundedRectangle(cornerRadius: 8))
                        } else {
                            VStack(spacing: 8) {
                                Image(systemName: "photo.badge.plus")
                                    .font(.largeTitle)
                                    .foregroundColor(.secondary)
                                Text("No Logo")
                                    .font(.caption)
                                    .foregroundColor(.secondary)
                            }
                        }
                    }
                    .onTapGesture {
                        selectLogo()
                    }

                    VStack(alignment: .leading, spacing: 8) {
                        Button("Choose Image") {
                            selectLogo()
                        }

                        Text("PNG or JPG, max 2MB")
                            .font(.caption)
                            .foregroundColor(.secondary)
                    }
                }
            }

            // Colors
            HStack(spacing: 40) {
                VStack(alignment: .leading, spacing: 8) {
                    Text("Primary Color")
                        .font(.headline)

                    ColorPicker("", selection: $primaryColor, supportsOpacity: false)
                        .labelsHidden()
                        .frame(width: 60, height: 40)
                }

                VStack(alignment: .leading, spacing: 8) {
                    Text("Secondary Color")
                        .font(.headline)

                    ColorPicker("", selection: $secondaryColor, supportsOpacity: false)
                        .labelsHidden()
                        .frame(width: 60, height: 40)
                }
            }

            // Font
            VStack(alignment: .leading, spacing: 8) {
                Text("Font Style")
                    .font(.headline)

                Picker("Font", selection: $fontFamily) {
                    ForEach(fontFamilies, id: \.self) { font in
                        Text(font)
                            .font(.custom(font, size: 14))
                            .tag(font)
                    }
                }
                .pickerStyle(.menu)
                .frame(width: 200)
            }

            // Preview
            VStack(alignment: .leading, spacing: 8) {
                Text("Preview")
                    .font(.headline)

                brandPreview
            }
        }
        .frame(maxWidth: 600)
    }

    private var brandPreview: some View {
        VStack(spacing: 0) {
            // Header bar
            HStack {
                if let image = logoImage {
                    Image(nsImage: image)
                        .resizable()
                        .scaledToFit()
                        .frame(width: 40, height: 40)
                        .clipShape(Circle())
                }

                Text(businessName.isEmpty ? "Your Business" : businessName)
                    .font(.custom(fontFamily, size: 18))
                    .fontWeight(.bold)
                    .foregroundColor(secondaryColor)

                Spacer()
            }
            .padding()
            .background(primaryColor)

            // Content preview
            VStack(alignment: .leading, spacing: 12) {
                Text("New handmade items just arrived! ✨")
                    .font(.custom(fontFamily, size: 16))

                Text("#FirstMonday #Handmade #ShopLocal")
                    .font(.custom(fontFamily, size: 14))
                    .foregroundColor(primaryColor)
            }
            .padding()
            .frame(maxWidth: .infinity, alignment: .leading)
            .background(Color(.textBackgroundColor))
        }
        .cornerRadius(12)
        .shadow(radius: 4)
    }

    // MARK: - Step 3: Social

    private var step3Social: some View {
        VStack(alignment: .leading, spacing: 24) {
            Text("Social Media Handles")
                .font(.title2.bold())

            Text("Connect your social accounts for easy posting")
                .foregroundColor(.secondary)

            VStack(spacing: 16) {
                socialField(platform: "Instagram", icon: "camera.circle.fill", color: .pink, binding: $instagram)
                socialField(platform: "TikTok", icon: "music.note", color: .black, binding: $tiktok)
                socialField(platform: "Facebook", icon: "person.2.circle.fill", color: .blue, binding: $facebook)
            }

            Text("You can add more accounts later in settings")
                .font(.caption)
                .foregroundColor(.secondary)
        }
        .frame(maxWidth: 600)
    }

    private func socialField(platform: String, icon: String, color: Color, binding: Binding<String>) -> some View {
        HStack(spacing: 12) {
            Image(systemName: icon)
                .font(.title2)
                .foregroundColor(color)
                .frame(width: 30)

            Text(platform)
                .frame(width: 100, alignment: .leading)

            TextField("@username", text: binding)
                .textFieldStyle(.roundedBorder)
        }
    }

    // MARK: - Footer

    private var footer: some View {
        HStack {
            if currentStep > 1 {
                Button("Back") {
                    withAnimation {
                        currentStep -= 1
                    }
                }
                .buttonStyle(.bordered)
            }

            Spacer()

            if let error = errorMessage {
                Text(error)
                    .foregroundColor(.red)
                    .font(.caption)
            }

            if currentStep < 3 {
                Button("Continue") {
                    withAnimation {
                        currentStep += 1
                    }
                }
                .buttonStyle(.borderedProminent)
                .disabled(currentStep == 1 && businessName.isEmpty)
            } else {
                Button(action: saveBrand) {
                    HStack {
                        if isLoading {
                            ProgressView()
                                .scaleEffect(0.8)
                        }
                        Text("Complete Setup")
                    }
                }
                .buttonStyle(.borderedProminent)
                .disabled(isLoading)
            }
        }
        .padding(24)
        .background(Color(.windowBackgroundColor))
    }

    // MARK: - Actions

    private func selectLogo() {
        let panel = NSOpenPanel()
        panel.allowedContentTypes = [.png, .jpeg]
        panel.allowsMultipleSelection = false

        if panel.runModal() == .OK, let url = panel.url {
            logoPath = url.path
            logoImage = NSImage(contentsOf: url)
        }
    }

    private func saveBrand() {
        guard let user = appState.currentUser else { return }

        isLoading = true
        errorMessage = nil

        let brand = Brand(
            id: UUID().uuidString,
            userId: user.id,
            businessName: businessName,
            businessType: businessType,
            description: description,
            primaryColor: primaryColor.toHex(),
            secondaryColor: secondaryColor.toHex(),
            fontFamily: fontFamily,
            logoPath: logoPath,
            socialHandles: SocialHandles(
                instagram: instagram.isEmpty ? nil : instagram,
                tiktok: tiktok.isEmpty ? nil : tiktok,
                facebook: facebook.isEmpty ? nil : facebook
            ),
            createdAt: Date(),
            updatedAt: Date()
        )

        Task {
            do {
                try await appState.updateBrand(brand)
            } catch {
                errorMessage = error.localizedDescription
            }
            isLoading = false
        }
    }
}


