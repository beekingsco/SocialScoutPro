import SwiftUI

struct AuthView: View {
    @State private var isSignUp = false

    var body: some View {
        ZStack {
            // Background gradient
            LinearGradient(
                colors: [
                    Color(red: 0.98, green: 0.42, blue: 0.21),  // First Monday Orange
                    Color(red: 0.85, green: 0.25, blue: 0.15)
                ],
                startPoint: .topLeading,
                endPoint: .bottomTrailing
            )
            .ignoresSafeArea()

            HStack(spacing: 0) {
                // Left side - Branding
                VStack(spacing: 24) {
                    Spacer()

                    Image(systemName: "video.badge.waveform.fill")
                        .font(.system(size: 80))
                        .foregroundColor(.white)

                    Text("Visit First Monday")
                        .font(.system(size: 42, weight: .bold, design: .rounded))
                        .foregroundColor(.white)

                    Text("Turn vendor videos into\nscroll-stopping content")
                        .font(.title2)
                        .foregroundColor(.white.opacity(0.9))
                        .multilineTextAlignment(.center)

                    Spacer()

                    // Features
                    VStack(alignment: .leading, spacing: 16) {
                        FeatureRow(icon: "wand.and.stars", text: "AI-powered clip suggestions")
                        FeatureRow(icon: "captions.bubble.fill", text: "Auto-generated captions")
                        FeatureRow(icon: "calendar.badge.clock", text: "Smart post scheduling")
                        FeatureRow(icon: "paintbrush.fill", text: "Brand customization")
                    }
                    .padding(.horizontal, 40)

                    Spacer()
                }
                .frame(maxWidth: .infinity)

                // Right side - Auth form
                VStack {
                    if isSignUp {
                        SignUpForm(showSignIn: { isSignUp = false })
                    } else {
                        SignInForm(showSignUp: { isSignUp = true })
                    }
                }
                .frame(width: 450)
                .background(Color(.windowBackgroundColor))
            }
        }
    }
}

struct FeatureRow: View {
    let icon: String
    let text: String

    var body: some View {
        HStack(spacing: 12) {
            Image(systemName: icon)
                .font(.title2)
                .foregroundColor(.white)
                .frame(width: 30)

            Text(text)
                .font(.body)
                .foregroundColor(.white.opacity(0.9))
        }
    }
}

// MARK: - Sign In Form

struct SignInForm: View {
    @EnvironmentObject var appState: AppState

    @State private var email = ""
    @State private var password = ""
    @State private var errorMessage: String?
    @State private var isLoading = false

    let showSignUp: () -> Void

    var body: some View {
        VStack(spacing: 32) {
            Spacer()

            // Header
            VStack(spacing: 8) {
                Text("Welcome Back")
                    .font(.largeTitle.bold())

                Text("Sign in to your account")
                    .foregroundColor(.secondary)
            }

            // Form
            VStack(spacing: 20) {
                VStack(alignment: .leading, spacing: 8) {
                    Text("Email")
                        .font(.headline)

                    TextField("you@example.com", text: $email)
                        .textFieldStyle(.roundedBorder)
                        .textContentType(.emailAddress)
                }

                VStack(alignment: .leading, spacing: 8) {
                    Text("Password")
                        .font(.headline)

                    SecureField("••••••••", text: $password)
                        .textFieldStyle(.roundedBorder)
                        .textContentType(.password)
                }

                if let error = errorMessage {
                    Text(error)
                        .foregroundColor(.red)
                        .font(.caption)
                }

                Button(action: signIn) {
                    HStack {
                        if isLoading {
                            ProgressView()
                                .scaleEffect(0.8)
                                .progressViewStyle(CircularProgressViewStyle(tint: .white))
                        }
                        Text("Sign In")
                            .fontWeight(.semibold)
                    }
                    .frame(maxWidth: .infinity)
                    .padding()
                    .background(Color.accentColor)
                    .foregroundColor(.white)
                    .cornerRadius(10)
                }
                .buttonStyle(.plain)
                .disabled(isLoading || email.isEmpty || password.isEmpty)
            }
            .padding(.horizontal, 40)

            Spacer()

            // Sign up link
            HStack {
                Text("Don't have an account?")
                    .foregroundColor(.secondary)

                Button("Sign Up") {
                    showSignUp()
                }
                .buttonStyle(.link)
            }
            .padding(.bottom, 32)
        }
    }

    private func signIn() {
        isLoading = true
        errorMessage = nil

        Task {
            do {
                try await appState.signIn(email: email, password: password)
            } catch {
                errorMessage = error.localizedDescription
            }
            isLoading = false
        }
    }
}

// MARK: - Sign Up Form

struct SignUpForm: View {
    @EnvironmentObject var appState: AppState
    @Environment(\.openURL) var openURL

    @State private var email = ""
    @State private var password = ""
    @State private var confirmPassword = ""
    @State private var businessName = ""
    @State private var errorMessage: String?
    @State private var isLoading = false

    let showSignIn: () -> Void

    var passwordsMatch: Bool {
        password == confirmPassword && !password.isEmpty
    }

    var isValid: Bool {
        !email.isEmpty && passwordsMatch && !businessName.isEmpty && password.count >= 8
    }

    var body: some View {
        VStack(spacing: 32) {
            Spacer()

            // Header
            VStack(spacing: 8) {
                Text("Get Started")
                    .font(.largeTitle.bold())

                Text("$150/month • Cancel anytime")
                    .foregroundColor(.secondary)
            }

            // Form
            VStack(spacing: 16) {
                VStack(alignment: .leading, spacing: 8) {
                    Text("Business Name")
                        .font(.headline)

                    TextField("Your Business", text: $businessName)
                        .textFieldStyle(.roundedBorder)
                }

                VStack(alignment: .leading, spacing: 8) {
                    Text("Email")
                        .font(.headline)

                    TextField("you@example.com", text: $email)
                        .textFieldStyle(.roundedBorder)
                        .textContentType(.emailAddress)
                }

                VStack(alignment: .leading, spacing: 8) {
                    Text("Password")
                        .font(.headline)

                    SecureField("Min. 8 characters", text: $password)
                        .textFieldStyle(.roundedBorder)
                        .textContentType(.newPassword)
                }

                VStack(alignment: .leading, spacing: 8) {
                    Text("Confirm Password")
                        .font(.headline)

                    SecureField("••••••••", text: $confirmPassword)
                        .textFieldStyle(.roundedBorder)
                        .textContentType(.newPassword)

                    if !confirmPassword.isEmpty && !passwordsMatch {
                        Text("Passwords don't match")
                            .foregroundColor(.red)
                            .font(.caption)
                    }
                }

                if let error = errorMessage {
                    Text(error)
                        .foregroundColor(.red)
                        .font(.caption)
                }

                Button(action: signUp) {
                    HStack {
                        if isLoading {
                            ProgressView()
                                .scaleEffect(0.8)
                                .progressViewStyle(CircularProgressViewStyle(tint: .white))
                        }
                        Text("Continue to Payment")
                            .fontWeight(.semibold)
                    }
                    .frame(maxWidth: .infinity)
                    .padding()
                    .background(isValid ? Color.accentColor : Color.gray)
                    .foregroundColor(.white)
                    .cornerRadius(10)
                }
                .buttonStyle(.plain)
                .disabled(isLoading || !isValid)
            }
            .padding(.horizontal, 40)

            Spacer()

            // Sign in link
            HStack {
                Text("Already have an account?")
                    .foregroundColor(.secondary)

                Button("Sign In") {
                    showSignIn()
                }
                .buttonStyle(.link)
            }
            .padding(.bottom, 32)
        }
    }

    private func signUp() {
        isLoading = true
        errorMessage = nil

        Task {
            do {
                let checkoutUrl = try await appState.signUp(
                    email: email,
                    password: password,
                    businessName: businessName
                )

                // Open Stripe checkout
                if let url = URL(string: checkoutUrl) {
                    openURL(url)
                }
            } catch {
                errorMessage = error.localizedDescription
            }
            isLoading = false
        }
    }
}


