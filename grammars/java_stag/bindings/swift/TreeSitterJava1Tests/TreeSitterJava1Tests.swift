import XCTest
import SwiftTreeSitter
import TreeSitterJava1

final class TreeSitterJava1Tests: XCTestCase {
    func testCanLoadGrammar() throws {
        let parser = Parser()
        let language = Language(language: tree_sitter_java1())
        XCTAssertNoThrow(try parser.setLanguage(language),
                         "Error loading Java1 grammar")
    }
}
