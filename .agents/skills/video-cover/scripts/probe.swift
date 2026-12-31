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
let diagnostics = CommandLine.arguments.contains("--scene-features")
let stamps = CommandLine.arguments.count > 2
    ? CommandLine.arguments.dropFirst(2).compactMap { Double($0) }
    : (0..<18).map { seconds * (Double($0)+0.5)/18 }
for stamp in stamps {
    autoreleasepool {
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
        var record:[String:Any] = ["tag":tag,"seconds":stamp,"face":face,"ratio":Double(image.width)/Double(image.height),
            "eyes":eyes,"chin":focus?.minY ?? 0,"sharp":sharp,"person":person?.height ?? 0,"focus":focus?.midX ?? 0.5,
            "large":large.count,"clipped":focus.map { $0.minY < 0.02 || $0.maxY > 0.99 } ?? false,
            "top":top,"bottom":bottom,"busy":side[1],"light":side[0],"lines":boxes.count,
            "upper":blocked(true),"lower":blocked(false),
            "headline":boxes.contains { $0.width>0.26 && $0.midY>0.72 && $0.height>0.027 }]
        // Douyin closing cards share a navy gradient and a flat footer around
        // the centred logo. Check both layouts without relying on OCR language.
        if stamp >= seconds-5 {
            let portrait = image.height > image.width
            func navy(_ rows:Range<Int>, _ target:Int) -> Bool {
                let margin = portrait ? 28 : 16
                var matches=0
                for y in rows {
                    for x in 0..<96 where x < margin || x >= 96-margin {
                        let i=4*(96*y+x)
                        let blue=Int(pixels[i+2])-Int(pixels[i])
                        if abs(luma(i)-target) <= 7 && (5...26).contains(blue) { matches += 1 }
                    }
                }
                return matches*10 >= rows.count*2*margin*9
            }
            func bright(_ rows:Range<Int>) -> Bool {
                rows.contains { y in (30..<66).contains { x in luma(4*(96*y+x)) > 75 } }
            }
            if navy(75..<96,16) && navy(13..<26,portrait ? 26 : 17) && bright(39..<68) && bright(78..<95) {
                record["endCard"]=true
            }
        }
        if diagnostics {
            let bodies = (humans.results ?? []).map { $0.boundingBox }.filter { $0.height >= 0.28 }
            let heads = (faces.results ?? []).map { $0.boundingBox }.filter { $0.height >= 0.065 }
            // Include small people in wide shots and measure pale UI panels.
            record["distant"] = (humans.results ?? []).filter { $0.boundingBox.height >= 0.10 }.count
            let centerPixels = (24..<72).flatMap { y in (12..<84).map { x in 4*(96*y+x) } }
            let white = centerPixels.filter { min(pixels[$0],pixels[$0+1],pixels[$0+2]) > 220 }
            record["white"] = 100*white.count/centerPixels.count
            record["heads"] = heads.count
            record["head"] = heads.map { $0.height }.max() ?? 0
            record["bodies"] = bodies.count
            record["width"] = person?.width ?? 0
            record["texts"] = text.count
            record["middle"] = text.filter { $0.midY > 0.27 && $0.midY < 0.73 }.count
            record["center"] = region(30..<66)[1]
            let next = CMTime(seconds:min(seconds-0.01,stamp+0.16),preferredTimescale:600)
            if let nearby = try? grab.copyCGImage(at:next,actualTime:nil) {
                let indices = stride(from:0,to:96*96*4,by:16)
                let before = indices.map(luma)
                ctx.draw(nearby,in:CGRect(x:0,y:0,width:96,height:96))
                let changes = zip(before,indices).filter { abs($0.0-luma($0.1)) > 24 }
                record["motion"] = 100*changes.count/before.count
            }
        }
        if let data = try? JSONSerialization.data(withJSONObject:record) {
            print(String(decoding:data,as:UTF8.self))
        }
    }
}
