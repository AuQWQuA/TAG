// swift-tools-version:5.3

import Foundation
import PackageDescription

var sources = ["src/parser.c"]
if FileManager.default.fileExists(atPath: "src/scanner.c") {
    sources.append("src/scanner.c")
}

let package = Package(
    name: "TreeSitterPython1",
    products: [
        .library(name: "TreeSitterPython1", targets: ["TreeSitterPython1"]),
    ],
    dependencies: [
        .package(name: "SwiftTreeSitter", url: "https://github.com/tree-sitter/swift-tree-sitter", from: "0.9.0"),
    ],
    targets: [
        .target(
            name: "TreeSitterPython1",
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
            name: "TreeSitterPython1Tests",
            dependencies: [
                "SwiftTreeSitter",
                "TreeSitterPython1",
            ],
            path: "bindings/swift/TreeSitterPython1Tests"
        )
    ],
    cLanguageStandard: .c11
)
