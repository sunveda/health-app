import XCTest

extension XCUIApplication {
    // Short, controlled drags avoid skipping a row on compact screens. Recompute
    // coordinates on each call because some checks rotate between interactions.
    func reveal(_ target: XCUIElement, towardTop: Bool = false, coordinateTap: Bool = false,
                file: StaticString = #filePath, line: UInt = #line) {
        let window = windows.firstMatch
        // The expense menu consumes drags that start on its value. Use the
        // outer list inset instead of dragging from the middle of a control.
        // In landscape the inset is outside the scrollable area.
        let bounds = window.frame
        let landscape = bounds.width > bounds.height
        let x: CGFloat = landscape ? 0.5 : 0.035
        let top = window.coordinate(withNormalizedOffset: CGVector(dx: x, dy: landscape ? 0.37 : 0.32))
        let bottom = window.coordinate(withNormalizedOffset: CGVector(dx: x, dy: landscape ? 0.68 : 0.71))
        for attempt in 0...20 {
            var up = towardTop
            if target.exists {
                let frame = target.frame
                let height = bounds.height
                // On iPad the year picker can be fully visible in the top
                // fifth of the window. Scrolling back any further just bounces.
                let clearOfBar = !towardTop || frame.midY > height * 0.2 ||
                    (coordinateTap && navigationBars.firstMatch.exists &&
                     frame.minY >= navigationBars.firstMatch.frame.maxY)
                // A menu label or switch can be partly hittable while the planned
                // tap still lands on a floating tab. Scroll the value clear first.
                let clearOfTabs = !coordinateTap || frame.midY < height * 0.68
                if target.isHittable && clearOfBar && clearOfTabs { return }
                if frame.maxY < height * 0.25 { up = true }
                if frame.midY > height * 0.68 { up = false }
            }
            if attempt == 20 { break }
            let from = up ? top : bottom
            from.press(forDuration: 0.05, thenDragTo: up ? bottom : top,
                       withVelocity: landscape ? .slow : .default, thenHoldForDuration: 0.2)
        }
        XCTFail("Cannot reach " + target.description, file: file, line: line)
    }

    func tapRow(_ target: XCUIElement, towardTop: Bool = false,
                file: StaticString = #filePath, line: UInt = #line) {
        reveal(target, towardTop: towardTop, file: file, line: line)
        target.tap()
    }
}
