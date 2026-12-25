import Foundation

// Swift port of backend/app/localization/ocr_parser.py. Pinned by
// packages/contracts/test_vectors/ocr_cases.json (SignageParserTests).

public struct OCRLine: Codable, Sendable {
    public var text: String
    public var confidence: Double
    public init(text: String, confidence: Double) { self.text = text; self.confidence = confidence }
}

public struct SignCandidate: Sendable, Hashable {
    public var field: String
    public var value: FieldValue
    public var confidence: Double
    public var raw: String
    public var rule: String
}

public struct ParsedSignage: Sendable {
    public var floor: [SignCandidate] = []
    public var zone: [SignCandidate] = []
    public var spot: [SignCandidate] = []
    public var colour: [SignCandidate] = []
    public var elevator: [SignCandidate] = []
    public var landmarks: [SignCandidate] = []
    public var rejected: [(text: String, reason: String)] = []
    public var conflicts: [String] = []

    public func best(_ field: KeyPath<ParsedSignage, [SignCandidate]>) -> SignCandidate? {
        self[keyPath: field].max { $0.confidence < $1.confidence }
    }

    public func observations(at date: Date, photoID: String) -> [ParkingObservation] {
        var out: [ParkingObservation] = []
        for (name, list) in [("floor", floor), ("zone", zone), ("spot", spot)] {
            out += list.map { ParkingObservation(field: name, value: $0.value, source: .ocr, observedAt: date,
                                          confidence: $0.confidence, evidenceID: photoID) }
        }
        return out
    }
}

public final class SignageParser: @unchecked Sendable {
    private let r: RegionProfile
    private let minConf: Double
    private let pFloorWordMinus, pFloorWordSigned, pFloorReversed, pMinusWord: NSRegularExpression
    private let pBasement, pLabelFloor: NSRegularExpression?
    private let pBareSigned, pZoneWord, pZoneColour, pSpotWord, pLetterNumber, pBareNumber, pSingleLetter: NSRegularExpression
    private let pElevator, pLongDigits, pSevenEight, pHebrew: NSRegularExpression
    private let plates: [NSRegularExpression]

    private static let heb = "\u{05D0}-\u{05EA}"

    public init(region: RegionProfile = .israel, minLineConfidence: Double = 0.4) {
        r = region; minConf = minLineConfidence
        func alt(_ w: [String]) -> String { w.map { NSRegularExpression.escapedPattern(for: $0.uppercased()) }.joined(separator: "|") }
        func re(_ p: String) -> NSRegularExpression { try! NSRegularExpression(pattern: p) } // patterns are static
        let fw = alt(region.floorWords), mw = alt(region.minusWords), zw = alt(region.zoneWords), sw = alt(region.spotWords), ew = alt(region.elevatorWords)
        let h = "\u{05D0}-\u{05EA}"   // literal: Self.* is fine but keep init free of any self access
        pFloorWordMinus = re("(?:\(fw))\\s*(?:\(mw))\\s*(\\d{1,2})(?!\\d)")
        pFloorWordSigned = re("(?:\(fw))\\s*(-)?(\\d{1,2}(?:[.,]5)?)(-)?(?![\\d.,])")
        pFloorReversed = re("(?<![\\w.,])(-)?(\\d{1,2}(?:[.,]5)?)(-)?\\s*(?:\(fw))")
        pMinusWord = re("(?:^|\\s)(?:\(mw))\\s*(\\d{1,2})(?!\\d)")
        let bp = region.basementPrefixes.joined(), lp = region.labelOnlyFloorPrefixes.joined()
        pBasement = bp.isEmpty ? nil : re("(?<![A-Z0-9])([\(bp)])\\s?-?\\s?(\\d)(?!\\d)")
        pLabelFloor = lp.isEmpty ? nil : re("(?<![A-Z0-9])([\(lp)])\\s?(-)?\\s?(\\d)(?!\\d)")
        pBareSigned = re("^(-)\\s?(\\d{1,2})$|^(\\d{1,2})\\s?(-)$")
        pZoneWord = re("(?:\(zw))\\s*([A-Z]|[\(h)])(?![A-Z\(h)0-9])")
        pZoneColour = re("(?:\(zw))\\s*([\(h)A-Z]{3,})")
        pSpotWord = re("(?:\(sw))\\s*(?:מס['׳]?|NO\\.?|#)?\\s*([A-Z]?-?\\d{1,4})(?!\\d)")
        pLetterNumber = re("(?<![A-Z0-9])([A-Z])-?(\\d{2,4})(?!\\d)")
        pBareNumber = re("^(\\d{2,4})$")
        pSingleLetter = re("^([A-Z])$")
        pElevator = re("(?:\(ew))(?:\\s*([A-Z0-9\(h)]{1,2}))?(?![A-Z\(h)])")
        pLongDigits = re("\\d[\\d\\-\\s.]{5,}\\d")
        pSevenEight = re("\\b\\d{7,8}\\b")
        pHebrew = re("[\\x{0590}-\\x{05FF}]")
        plates = region.platePatterns.map { re($0) }
    }

    public static func normalise(_ text: String) -> String {
        var t = text.precomposedStringWithCompatibilityMapping
        let bidi: Set<Character> = ["\u{200E}", "\u{200F}", "\u{202A}", "\u{202B}", "\u{202C}", "\u{202D}", "\u{202E}",
                                    "\u{2066}", "\u{2067}", "\u{2068}", "\u{2069}"]
        t.removeAll { bidi.contains($0) }
        for d in ["\u{2212}", "\u{2013}", "\u{2014}", "\u{2010}", "\u{2011}", "\u{05BE}"] { t = t.replacingOccurrences(of: d, with: "-") }
        t = t.replacingOccurrences(of: "\\s+", with: " ", options: .regularExpression).trimmingCharacters(in: .whitespaces)
        return t.uppercased()
    }

    public func parse(_ lines: [OCRLine]) -> ParsedSignage {
        var out = ParsedSignage()
        for line in lines {
            let trimmed = line.text.trimmingCharacters(in: .whitespaces)
            if line.confidence < minConf || trimmed.isEmpty {
                if !trimmed.isEmpty { out.rejected.append((line.text, "low_ocr_confidence")) }
                continue
            }
            let text = stripPlates(fixReversedHebrew(Self.normalise(line.text)), &out)
            if text.isEmpty { continue }
            parseLine(text, line.confidence, &out)
        }
        detectConflicts(&out)
        return out
    }

    // MARK: - internals
    /// OCR may emit Hebrew in visual (reversed) order; flip a token only if its reverse is a known keyword.
    private func fixReversedHebrew(_ text: String) -> String {
        let finals: [Character: Character] = ["ך": "כ", "ם": "מ", "ן": "נ", "ף": "פ", "ץ": "צ"]
        func unfinal(_ s: String) -> String { String(s.map { finals[$0] ?? $0 }) }
        let words = r.floorWords + r.minusWords + r.zoneWords + r.spotWords + r.elevatorWords + Array(r.colourWords.keys)
        let lex = Set(words.filter { $0.unicodeScalars.contains { (0x05D0...0x05EA).contains($0.value) } }.map(unfinal))
        let ns = text as NSString
        var out = text
        let rx = try! NSRegularExpression(pattern: "[\\x{05D0}-\\x{05EA}]{2,}")
        for m in rx.matches(in: text, range: NSRange(location: 0, length: ns.length)).reversed() {
            let tok = ns.substring(with: m.range)
            if lex.contains(unfinal(tok)) { continue }
            let rev = String(tok.reversed())
            if lex.contains(unfinal(rev)) { out = (out as NSString).replacingCharacters(in: m.range, with: rev) }
        }
        return out
    }
    private func isPlate(_ s: String) -> Bool {
        let ns = s.trimmingCharacters(in: .whitespaces) as NSString
        return plates.contains { $0.firstMatch(in: ns as String, range: NSRange(location: 0, length: ns.length)) != nil }
    }

    private func stripPlates(_ input: String, _ out: inout ParsedSignage) -> String {
        var text = input
        for m in matches(pLongDigits, text).reversed() {
            let tok = sub(text, m.range)
            if tok.filter(\.isNumber).count < 7 { continue }
            out.rejected.append((tok, isPlate(tok) ? "licence_plate_format" : "long_number_not_a_spot"))
            text = (text as NSString).replacingCharacters(in: m.range, with: " ")
        }
        for m in matches(pSevenEight, text).reversed() {
            let tok = sub(text, m.range)
            out.rejected.append((tok, isPlate(tok) ? "licence_plate_format" : "long_number_not_a_spot"))
            text = (text as NSString).replacingCharacters(in: m.range, with: " ")
        }
        return text.replacingOccurrences(of: "\\s+", with: " ", options: .regularExpression).trimmingCharacters(in: .whitespaces)
    }

    private func matches(_ re: NSRegularExpression, _ s: String) -> [NSTextCheckingResult] {
        re.matches(in: s, range: NSRange(location: 0, length: (s as NSString).length))
    }
    private func sub(_ s: String, _ r: NSRange) -> String { r.location == NSNotFound ? "" : (s as NSString).substring(with: r) }
    private func grp(_ s: String, _ m: NSTextCheckingResult, _ i: Int) -> String? {
        let r = m.range(at: i); return r.location == NSNotFound ? nil : (s as NSString).substring(with: r)
    }
    private func overlaps(_ a: NSRange, _ spans: [NSRange]) -> Bool { spans.contains { NSIntersectionRange($0, a).length > 0 } }

    private func signed(_ num: String, _ negative: Bool) -> FloorValue {
        let n = num.replacingOccurrences(of: ",", with: ".")
        if n.contains("."), let v = Double(n) {
            let txt = v == v.rounded() ? String(Int(v)) : String(v)
            return FloorValue(label: (negative ? "-" : "") + txt, level: nil)
        }
        let i = Int(n) ?? 0
        return negative ? FloorValue(label: "-\(i)", level: -i) : FloorValue(label: "\(i)", level: i)
    }

    private func add(_ list: inout [SignCandidate], _ f: String, _ v: FieldValue, _ c: Double, _ raw: String, _ rule: String) {
        list.append(SignCandidate(field: f, value: v, confidence: (c * 1000).rounded() / 1000, raw: raw, rule: rule))
    }

    private func parseLine(_ t: String, _ conf: Double, _ out: inout ParsedSignage) {
        var used: [NSRange] = []
        let hasHebrew = !matches(pHebrew, t).isEmpty

        for m in matches(pFloorWordMinus, t) {
            let n = Int(grp(t, m, 1)!)!
            add(&out.floor, "floor", .floor(FloorValue(label: "-\(n)", level: -n)), conf * 0.98, sub(t, m.range), "floor_word_minus")
            used.append(m.range)
        }
        for m in matches(pFloorWordSigned, t) where !overlaps(m.range, used) {
            let neg = grp(t, m, 1) != nil || (grp(t, m, 3) != nil && hasHebrew)
            add(&out.floor, "floor", .floor(signed(grp(t, m, 2)!, neg)), conf * 0.95, sub(t, m.range), "floor_word")
            used.append(m.range)
        }
        for m in matches(pFloorReversed, t) where !overlaps(m.range, used) {
            let neg = grp(t, m, 1) != nil || grp(t, m, 3) != nil
            add(&out.floor, "floor", .floor(signed(grp(t, m, 2)!, neg)), conf * 0.9, sub(t, m.range), "floor_reversed_bidi")
            used.append(m.range)
        }
        for m in matches(pMinusWord, t) where !overlaps(m.range, used) {
            let n = Int(grp(t, m, 1)!)!
            add(&out.floor, "floor", .floor(FloorValue(label: "-\(n)", level: -n)), conf * 0.85,
                sub(t, m.range).trimmingCharacters(in: .whitespaces), "minus_word")
            used.append(m.range)
        }
        if let p = pBasement {
            for m in matches(p, t) where !overlaps(m.range, used) {
                let n = Int(grp(t, m, 2)!)!
                add(&out.floor, "floor", .floor(FloorValue(label: grp(t, m, 1)! + "\(n)", level: -n)), conf * 0.9, sub(t, m.range), "basement_prefix")
                used.append(m.range)
            }
        }
        if let p = pLabelFloor {
            for m in matches(p, t) where !overlaps(m.range, used) {
                let n = Int(grp(t, m, 3)!)!, pre = grp(t, m, 1)!
                if grp(t, m, 2) != nil {
                    add(&out.floor, "floor", .floor(FloorValue(label: "\(pre)-\(n)", level: -n)), conf * 0.85, sub(t, m.range), "label_prefix_signed")
                } else {
                    add(&out.floor, "floor", .floor(FloorValue(label: "\(pre)\(n)", level: nil)), conf * 0.8, sub(t, m.range), "label_prefix")
                }
                used.append(m.range)
            }
        }
        if let m = matches(pBareSigned, t).first, !overlaps(m.range, used) {
            let n = Int(grp(t, m, 2) ?? grp(t, m, 3) ?? "0")!
            add(&out.floor, "floor", .floor(FloorValue(label: "-\(n)", level: -n)), conf * 0.6, sub(t, m.range), "bare_signed_number")
            used.append(m.range)
        }
        for m in matches(pElevator, t) {
            let whole = sub(t, m.range).trimmingCharacters(in: .whitespaces)
            let val = grp(t, m, 1).map { "\(whole.split(separator: " ").first ?? "") \($0)" } ?? whole
            add(&out.elevator, "elevator", .text(val), conf * 0.9, whole, "elevator_word")
            used.append(m.range)
        }
        for m in matches(pZoneWord, t) where !overlaps(m.range, used) {
            add(&out.zone, "zone", .text(grp(t, m, 1)!), conf * 0.95, sub(t, m.range), "zone_word")
            used.append(m.range)
        }
        for (word, colour) in r.colourWords {
            let w = NSRegularExpression.escapedPattern(for: word.uppercased())
            let re = try! NSRegularExpression(pattern: "(?<![\(Self.heb)A-Z])\(w)(?![\(Self.heb)A-Z])")
            for m in matches(re, t) {
                add(&out.colour, "colour", .text(colour), conf * 0.9, sub(t, m.range), "colour_word")
                if let zm = matches(pZoneColour, t).first, sub(t, zm.range).contains(word.uppercased()),
                   !out.zone.contains(where: { $0.rule == "zone_colour" }) {
                    add(&out.zone, "zone", .text(colour), conf * 0.9, sub(t, zm.range), "zone_colour")
                    used.append(zm.range)
                }
                used.append(m.range)
            }
        }
        for m in matches(pSpotWord, t) where !overlaps(m.range, used) {
            add(&out.spot, "spot", .text(grp(t, m, 1)!.replacingOccurrences(of: "-", with: "")), conf * 0.95, sub(t, m.range), "spot_word")
            used.append(m.range)
        }
        for m in matches(pLetterNumber, t) where !overlaps(m.range, used) {
            let letter = grp(t, m, 1)!, num = grp(t, m, 2)!
            add(&out.spot, "spot", .text(letter + num), conf * 0.8, sub(t, m.range), "letter_number")
            add(&out.zone, "zone", .text(letter), conf * 0.55, sub(t, m.range), "implied_by_spot")
            used.append(m.range)
        }
        if let m = matches(pBareNumber, t).first, !overlaps(m.range, used) {
            add(&out.spot, "spot", .text(grp(t, m, 1)!), conf * 0.5, sub(t, m.range), "bare_number"); used.append(m.range)
        }
        if let m = matches(pSingleLetter, t).first, !overlaps(m.range, used) {
            add(&out.zone, "zone", .text(grp(t, m, 1)!), conf * 0.7, sub(t, m.range), "single_letter"); used.append(m.range)
        }
        // landmarks: leftover words
        var rest = t as NSString
        for rg in used.sorted(by: { $0.location > $1.location }) where NSMaxRange(rg) <= rest.length {
            rest = rest.replacingCharacters(in: rg, with: " ") as NSString
        }
        let leftover = (rest as String).replacingOccurrences(of: "\\s+", with: " ", options: .regularExpression)
            .trimmingCharacters(in: CharacterSet(charactersIn: " -.,:"))
        let words = leftover.split(separator: " ").filter { $0.count >= 3 && !$0.allSatisfy(\.isNumber) }
        if !words.isEmpty && conf >= 0.6 && out.landmarks.count < 5 {
            let rule = r.stairsWords.contains { leftover.contains($0.uppercased()) } ? "stairs"
                : r.exitWords.contains { leftover.contains($0.uppercased()) } ? "exit" : "free_text"
            add(&out.landmarks, "landmark", .text(leftover), conf * 0.6, leftover, rule)
        }
    }

    private func detectConflicts(_ out: inout ParsedSignage) {
        for (name, list) in [("floor", out.floor), ("zone", out.zone), ("spot", out.spot)] {
            var best: [String: Double] = [:]
            for c in list {
                let key: String
                if case .floor(let f) = c.value { key = f.label } else { key = c.value.display }
                best[key] = max(best[key] ?? 0, c.confidence)
            }
            let ranked = best.values.sorted(by: >)
            if ranked.count >= 2 && ranked[1] >= 0.6 * ranked[0] { out.conflicts.append(name) }
        }
    }
}
