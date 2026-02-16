// swift-tools-version:5.3

import Foundation
import PackageDescription

var sources = ["src/parser.c"]
if FileManager.default.fileExists(atPath: "src/scanner.c") {
    sources.append("src/scanner.c")
}

let package = Package(
    name: "TreeSitterJava1",
    products: [
        .library(name: "TreeSitterJava1", targets: ["TreeSitterJava1"]),
    ],
    dependencies: [
        .package(name: "SwiftTreeSitter", url: "https://github.com/tree-sitter/swift-tree-sitter", from: "0.9.0"),
    ],
    targets: [
        .target(
            name: "TreeSitterJava1",
            dependencies: [],
            path: ".",
            sources: sources,
            resources: [
                .copy("queries")
            ],
            publicHeadersPath: "bindings/swift",
            cSettings: [.headerSearchPath("src")]
        ),
        .testTarget(
            name: "TreeSitterJava1Tests",
            dependencies: [
                "SwiftTreeSitter",
                "TreeSitterJava1",
            ],
            path: "bindings/swift/TreeSitterJava1Tests"
        )
    ],
    cLanguageStandard: .c11
)
