import AppKit
import Foundation
import Vision

func fail(_ message: String) -> Never {
    FileHandle.standardError.write((message + "\n").data(using: .utf8)!)
    exit(1)
}

func cgImage(from path: String) -> CGImage? {
    guard let image = NSImage(contentsOfFile: path) else { return nil }
    var rect = NSRect(origin: .zero, size: image.size)
    return image.cgImage(forProposedRect: &rect, context: nil, hints: nil)
}

func encodeJSONObject(_ object: Any) -> String {
    guard JSONSerialization.isValidJSONObject(object),
          let data = try? JSONSerialization.data(withJSONObject: object, options: []),
          let text = String(data: data, encoding: .utf8) else {
        return "{\"error\":\"json-encode-failed\"}"
    }
    return text
}

let paths = Array(CommandLine.arguments.dropFirst())
if paths.isEmpty {
    fail("Usage: vision_ocr <image> [image...]")
}

for path in paths {
    guard let image = cgImage(from: path) else {
        print(encodeJSONObject([
            "image": path,
            "error": "cannot-read-image",
            "lines": [],
            "text": ""
        ]))
        continue
    }

    let request = VNRecognizeTextRequest()
    request.recognitionLevel = .accurate
    request.usesLanguageCorrection = true
    if #available(macOS 11.0, *) {
        request.recognitionLanguages = ["zh-Hans", "zh-Hant", "en-US"]
    }

    let handler = VNImageRequestHandler(cgImage: image, options: [:])
    do {
        try handler.perform([request])
    } catch {
        print(encodeJSONObject([
            "image": path,
            "error": "ocr-failed: \(error.localizedDescription)",
            "lines": [],
            "text": ""
        ]))
        continue
    }

    let observations = (request.results ?? []).sorted { left, right in
        let dy = abs(left.boundingBox.midY - right.boundingBox.midY)
        if dy > 0.015 {
            return left.boundingBox.midY > right.boundingBox.midY
        }
        return left.boundingBox.minX < right.boundingBox.minX
    }

    var lines: [[String: Any]] = []
    for observation in observations {
        guard let candidate = observation.topCandidates(1).first else { continue }
        let box = observation.boundingBox
        lines.append([
            "text": candidate.string,
            "confidence": Double(candidate.confidence),
            "bbox": [
                "x": Double(box.minX),
                "y": Double(box.minY),
                "w": Double(box.width),
                "h": Double(box.height)
            ]
        ])
    }

    let text = lines.compactMap { $0["text"] as? String }.joined(separator: "\n")
    print(encodeJSONObject([
        "image": path,
        "lines": lines,
        "text": text
    ]))
}

