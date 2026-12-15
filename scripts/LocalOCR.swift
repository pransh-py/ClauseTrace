import Foundation
import CoreGraphics
import Vision

// Loaded by the review worker. Both buffers are owned by the Python caller.
@_cdecl("read_pdf_page")
public func readPDFPage(_ raw: UnsafePointer<UInt8>, _ length: Int, _ number: Int32,
                        _ output: UnsafeMutablePointer<UInt8>, _ limit: Int) -> Int {
    return autoreleasepool {
        let data = Data(bytes: raw, count: length)
        guard let source = CGDataProvider(data: data as CFData),
              let document = CGPDFDocument(source), let page = document.page(at: Int(number)) else {return -1}
        let box = page.getBoxRect(.cropBox)
        guard box.width > 0 && box.height > 0 && box.width < 100000 && box.height < 100000 else {return -1}
        let scale = min(3, 2800 / max(box.width, box.height))
        let landscape = page.rotationAngle % 180 != 0
        let width = Int((landscape ? box.height : box.width) * scale)
        let height = Int((landscape ? box.width : box.height) * scale)
        guard let ctx = CGContext(data: nil, width: width, height: height, bitsPerComponent: 8,
                                  bytesPerRow: 0, space: CGColorSpaceCreateDeviceRGB(),
                                  bitmapInfo: CGImageAlphaInfo.noneSkipLast.rawValue) else {return -1}
        let frame = CGRect(x: 0, y: 0, width: width, height: height)
        ctx.setFillColor(gray: 1, alpha: 1)
        ctx.fill(frame)
        ctx.concatenate(page.getDrawingTransform(.cropBox, rect: frame, rotate: 0, preserveAspectRatio: true))
        ctx.drawPDFPage(page)
        guard let image = ctx.makeImage() else {return -1}
        let request = VNRecognizeTextRequest()
        request.recognitionLevel = .accurate
        request.usesLanguageCorrection = false
        do {
            try VNImageRequestHandler(cgImage: image).perform([request])
        } catch {return -1}
        let lines = (request.results ?? []).compactMap { $0.topCandidates(1).first?.string }
        let bytes = Array(lines.joined(separator: "\n").utf8)
        guard !bytes.isEmpty && bytes.count <= limit else {return -1}
        bytes.withUnsafeBufferPointer { output.update(from: $0.baseAddress!, count: $0.count) }
        return bytes.count
    }
}
