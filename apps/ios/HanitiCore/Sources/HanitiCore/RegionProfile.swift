import Foundation

/// Country-specific conventions live here, not in the engine (spec §3, ADR D-015).
public struct RegionProfile: Sendable {
    public var code: String
    public var defaultLocale: String
    public var timeZone: String
    public var platePatterns: [String]
    public var basementPrefixes: [String]
    public var labelOnlyFloorPrefixes: [String]
    public var floorWords, minusWords, zoneWords, spotWords, elevatorWords, stairsWords, exitWords: [String]
    public var colourWords: [String: String]

    public static let israel = RegionProfile(
        code: "IL", defaultLocale: "he-IL", timeZone: "Asia/Jerusalem",
        platePatterns: [#"^\d{2}[-\s.]?\d{3}[-\s.]?\d{2}$"#, #"^\d{3}[-\s.]?\d{2}[-\s.]?\d{3}$"#],
        basementPrefixes: ["B"], labelOnlyFloorPrefixes: ["P", "L"],
        floorWords: ["קומה", "קומת", "מפלס", "floor", "level"],
        minusWords: ["מינוס", "minus"],
        zoneWords: ["אזור", "איזור", "zone", "area", "section"],
        spotWords: ["חניה", "חנייה", "מקום", "spot", "space", "bay"],
        elevatorWords: ["מעלית", "מעליות", "elevator", "elevators", "lift", "lifts"],
        stairsWords: ["מדרגות", "חדר מדרגות", "stairs", "staircase"],
        exitWords: ["יציאה", "exit"],
        colourWords: ["כחול": "blue", "אדום": "red", "ירוק": "green", "צהוב": "yellow", "כתום": "orange",
                      "סגול": "purple", "ורוד": "pink", "לבן": "white", "שחור": "black", "אפור": "gray",
                      "תכלת": "light_blue", "חום": "brown", "טורקיז": "turquoise",
                      "blue": "blue", "red": "red", "green": "green", "yellow": "yellow", "orange": "orange",
                      "purple": "purple", "pink": "pink", "white": "white", "black": "black", "gray": "gray",
                      "grey": "gray", "brown": "brown", "turquoise": "turquoise"]
    )
}
