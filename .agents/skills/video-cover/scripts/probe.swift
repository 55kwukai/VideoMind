import AVFoundation
import Vision

let asset = AVURLAsset(url: URL(fileURLWithPath: CommandLine.arguments[1]))
let seconds = asset.duration.seconds
guard seconds.isFinite, seconds > 0 else { exit(1) }
let grab = AVAssetImageGenerator(asset: asset)
grab.appliesPreferredTrackTransform = true
grab.maximumSize = CGSize(width: 800, height: 800)
grab.requestedTimeToleranceBefore = .zero
grab.requestedTimeToleranceAfter = .zero
let fixed = CommandLine.arguments.count > 2 ? Double(CommandLine.arguments[2]) : nil
for i in 0..<(fixed == nil ? 18 : 1) {
    autoreleasepool {
        let stamp = fixed ?? seconds * (Double(i)+0.5)/18
        guard stamp >= 0 && stamp < seconds else { return }
        let time = CMTime(seconds: stamp, preferredTimescale: 600)
        guard let image = try? grab.copyCGImage(at: time, actualTime: nil) else { return }
        let faces = VNDetectFaceLandmarksRequest()
        let lines = VNDetectTextRectanglesRequest()
        let words = VNRecognizeTextRequest()
        words.recognitionLevel = .fast
        words.usesLanguageCorrection = false
        let humans = VNDetectHumanRectanglesRequest()
        humans.upperBodyOnly = false
        guard (try? VNImageRequestHandler(cgImage: image).perform([faces,lines,words,humans])) != nil else { return }
        let visible = (faces.results ?? []).map { $0.boundingBox }.filter { $0.height >= 0.105 }
        let text = (lines.results ?? []).map { $0.boundingBox }
        let large = (words.results ?? []).map { $0.boundingBox }.filter { $0.height > 0.045 && $0.width > 0.18 }
        let person = (humans.results ?? []).map { $0.boundingBox }.max { $0.height < $1.height }
        let focus = visible.max { $0.height < $1.height }
        let face = visible.map { $0.height }.max() ?? 0
        let tag = visible.count >= 2 ? "multi" : face >= 0.20 ? "solo" : text.count >= 10 ? "screen" : "other"
        // Downsample the background and the two potential title bands.
        guard let ctx = CGContext(data:nil,width:96,height:96,bitsPerComponent:8,bytesPerRow:384,
            space:CGColorSpaceCreateDeviceRGB(),bitmapInfo:CGImageAlphaInfo.noneSkipLast.rawValue) else { return }
        ctx.draw(image,in:CGRect(x:0,y:0,width:96,height:96))
        let pixels = ctx.data!.assumingMemoryBound(to:UInt8.self)
        func luma(_ i:Int) -> Int { (Int(pixels[i])*3 + Int(pixels[i+1])*6 + Int(pixels[i+2]))/10 }
        func region(_ rows:Range<Int>, _ sides:Bool=false) -> [Int] {
            var total=0, edges=0, count=0
            for y in rows {
                for x in 1..<96 where !sides || x<19 || x>77 {
                    let index = 4*(96*y+x), value = luma(index)
                    total += value
                    if abs(value-luma(index-4)) > 20 || abs(value-luma(index-384)) > 20 { edges += 1 }
                    count += 1
                }
            }
            return [total/count,100*edges/count]
        }
        let top=region(1..<29), bottom=region(67..<96), side=region(10..<86,true)
        let boxes = text.filter { $0.width > 0.12 }
        let sharp = region(25..<71)[1]
        func blocked(_ upper:Bool) -> Bool {
            (visible+boxes+large).contains { upper ? $0.maxY > 0.70 : $0.minY < 0.30 }
        }
        let landmarks = faces.results?.max { $0.boundingBox.height < $1.boundingBox.height }?.landmarks
        func openness(_ eye:VNFaceLandmarkRegion2D?) -> Double {
            guard let points = eye?.normalizedPoints, points.count >= 6 else { return 1 }
            let a = points[0], b = points[points.count/2]
            let dx = b.x-a.x, dy = b.y-a.y
            let heights = points.map { ($0.y-a.y)*dx - ($0.x-a.x)*dy }
            return (heights.max()! - heights.min()!) / max(0.00001,dx*dx+dy*dy)
        }
        let eyes = max(openness(landmarks?.leftEye),openness(landmarks?.rightEye))
        let record:[String:Any] = ["tag":tag,"seconds":stamp,"face":face,"ratio":Double(image.width)/Double(image.height),
            "eyes":eyes,"chin":focus?.minY ?? 0,"sharp":sharp,"person":person?.height ?? 0,"focus":focus?.midX ?? 0.5,
            "large":large.count,"clipped":focus.map { $0.minY < 0.02 || $0.maxY > 0.99 } ?? false,
            "top":top,"bottom":bottom,"busy":side[1],"light":side[0],"lines":boxes.count,
            "upper":blocked(true),"lower":blocked(false),
            "headline":boxes.contains { $0.width>0.26 && $0.midY>0.72 && $0.height>0.027 }]
        if let data = try? JSONSerialization.data(withJSONObject:record) {
            print(String(decoding:data,as:UTF8.self))
        }
    }
}
