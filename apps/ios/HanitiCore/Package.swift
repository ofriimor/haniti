// swift-tools-version:5.10
// Pure-Swift core (Foundation only) so it can also be built/tested with `swift test` on macOS or Linux.
import PackageDescription

let package = Package(
    name: "HanitiCore",
    defaultLocalization: "he",
    platforms: [.iOS(.v17), .macOS(.v14), .watchOS(.v10)],
    products: [.library(name: "HanitiCore", targets: ["HanitiCore"])],
    targets: [
        .target(name: "HanitiCore"),
        .testTarget(name: "HanitiCoreTests", dependencies: ["HanitiCore"]),
    ]
)
