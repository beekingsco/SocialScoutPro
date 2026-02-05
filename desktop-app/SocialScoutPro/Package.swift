// swift-tools-version:5.9
import PackageDescription

let package = Package(
    name: "SocialScoutPro",
    platforms: [
        .macOS(.v14)
    ],
    products: [
        .executable(name: "SocialScoutPro", targets: ["SocialScoutPro"])
    ],
    dependencies: [
        // Keychain access for secure credential storage
        .package(url: "https://github.com/kishikawakatsumi/KeychainAccess.git", from: "4.2.2"),
    ],
    targets: [
        .executableTarget(
            name: "SocialScoutPro",
            dependencies: [
                "KeychainAccess",
            ],
            path: "Sources"
        ),
    ]
)
