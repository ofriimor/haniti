import Foundation
import ParkTraceCore
import UIKit
import Vision

/// On-device sign recognition. Photos are never uploaded (privacy principle #4).
/// NOTE: Hebrew support of VNRecognizeTextRequest is checked at runtime via
/// supportedRecognitionLanguages(); it was NOT verified on a device during this build.
enum SignOCR {
    static func recognise(_ image: UIImage) async throws -> [OCRLine] {
        guard let cg = image.cgImage else { return [] }
        return try await withCheckedThrowingContinuation { cont in
            let request = VNRecognizeTextRequest { req, err in
                if let err { cont.resume(throwing: err); return }
                let lines = (req.results as? [VNRecognizedTextObservation] ?? []).flatMap { obs in
                    obs.topCandidates(3).map { OCRLine(text: $0.string, confidence: Double($0.confidence)) }
                }
                cont.resume(returning: lines)
            }
            request.recognitionLevel = .accurate
            request.usesLanguageCorrection = false   // sign codes like "C124" must not be "corrected"
            let wanted = ["he-IL", "en-US"]
            let supported = (try? request.supportedRecognitionLanguages()) ?? ["en-US"]
            request.recognitionLanguages = wanted.filter(supported.contains).isEmpty ? ["en-US"] : wanted.filter(supported.contains)
            let handler = VNImageRequestHandler(cgImage: cg, orientation: .init(image.imageOrientation))
            do { try handler.perform([request]) } catch { cont.resume(throwing: error) }
        }
    }

    /// Saves the photo locally (file protection on), parses it, returns observations.
    static func process(_ image: UIImage, sessionID: String) async -> (filename: String?, parsed: ParsedSignage?) {
        let filename = "\(sessionID)-\(Int(Date().timeIntervalSince1970)).jpg"
        if let data = image.jpegData(compressionQuality: 0.7) {
            try? data.write(to: SharedContainer.photos.appendingPathComponent(filename), options: [.atomic, .completeFileProtection])
        }
        guard let lines = try? await recognise(image), !lines.isEmpty else { return (filename, nil) }
        return (filename, SignageParser().parse(lines))
    }
}

extension CGImagePropertyOrientation {
    init(_ o: UIImage.Orientation) {
        switch o {
        case .up: self = .up; case .down: self = .down; case .left: self = .left; case .right: self = .right
        case .upMirrored: self = .upMirrored; case .downMirrored: self = .downMirrored
        case .leftMirrored: self = .leftMirrored; case .rightMirrored: self = .rightMirrored
        @unknown default: self = .up
        }
    }
}
