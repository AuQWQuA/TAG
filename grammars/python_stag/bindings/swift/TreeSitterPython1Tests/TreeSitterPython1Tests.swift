import XCTest
import SwiftTreeSitter
import TreeSitterPython1

final class TreeSitterPython1Tests: XCTestCase {
    func testCanLoadGrammar() throws {
        let parser = Parser()
        let language = Language(language: tree_sitter_python1())
        XCTAssertNoThrow(try parser.setLanguage(language),
                         "Error loading Python1 grammar")
    }
}
