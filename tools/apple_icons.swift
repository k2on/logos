// swift tools/apple_icons.swift OUT_DIR
//
// Renders the icons of Apple's own apps on this Mac, as macOS draws them,
// in light and dark, at 1024px: <app>-light.png and <app>-dark.png. They
// are a benchmark for grading our icons against, not material for them.

import AppKit

let out = URL(fileURLWithPath: CommandLine.arguments[1])
try FileManager.default.createDirectory(at: out, withIntermediateDirectories: true)

let apps = [
    "Safari", "Mail", "Photos", "Calendar", "Notes", "Reminders", "Maps", "Music",
    "Podcasts", "Weather", "Clock", "Calculator", "Freeform", "Passwords", "Home",
    "Messages", "FaceTime", "Contacts", "Preview", "TV", "News", "Stocks", "Books",
    "App Store", "System Settings", "Journal", "Phone", "Games", "Find My", "Shortcuts",
]
let dirs = ["/System/Applications", "/System/Applications/Utilities", "/Applications"]

func render(_ icon: NSImage, appearance: NSAppearance.Name, to url: URL) {
    let size = 1024
    guard let rep = NSBitmapImageRep(
        bitmapDataPlanes: nil, pixelsWide: size, pixelsHigh: size, bitsPerSample: 8,
        samplesPerPixel: 4, hasAlpha: true, isPlanar: false, colorSpaceName: .deviceRGB,
        bytesPerRow: 0, bitsPerPixel: 0) else { return }
    rep.size = NSSize(width: size, height: size)
    NSAppearance(named: appearance)!.performAsCurrentDrawingAppearance {
        NSGraphicsContext.saveGraphicsState()
        NSGraphicsContext.current = NSGraphicsContext(bitmapImageRep: rep)
        icon.draw(in: NSRect(x: 0, y: 0, width: size, height: size))
        NSGraphicsContext.restoreGraphicsState()
    }
    if let png = rep.representation(using: .png, properties: [:]) {
        try? png.write(to: url)
    }
}

var found = 0
for app in apps {
    guard let path = dirs.map({ "\($0)/\(app).app" }).first(where: { FileManager.default.fileExists(atPath: $0) }) else {
        print("missing: \(app)")
        continue
    }
    let icon = NSWorkspace.shared.icon(forFile: path)
    icon.size = NSSize(width: 1024, height: 1024)
    let name = app.lowercased().replacingOccurrences(of: " ", with: "-")
    render(icon, appearance: .aqua, to: out.appendingPathComponent("\(name)-light.png"))
    render(icon, appearance: .darkAqua, to: out.appendingPathComponent("\(name)-dark.png"))
    found += 1
}
print("rendered \(found) apps")
