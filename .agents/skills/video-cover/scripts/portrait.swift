import AVFoundation
import Vision
import CoreImage

let args = CommandLine.arguments
let input = URL(fileURLWithPath:args[1])
let dest = URL(fileURLWithPath:args[2])
let context = CIContext()
let rgb = CGColorSpace(name:CGColorSpace.sRGB)!
struct Candidate {
    let image: CIImage
    let seconds: Double
    let score: Double
    let eyes: CGPoint
    let chin: CGFloat
}

func evaluate(_ image: CIImage, _ time: Double, automatic: Bool) throws -> Candidate? {
    let detect = VNDetectFaceLandmarksRequest()
    let handler = VNImageRequestHandler(ciImage:image)
    try handler.perform([detect])
    guard let faces = detect.results, faces.count == 1, let face = faces.first,
          let marks = face.landmarks, let left = marks.leftEye, let right = marks.rightEye,
          let contour = marks.faceContour else { return nil }
    let size = image.extent.size
    func rect(_ region: VNFaceLandmarkRegion2D) -> CGRect {
        region.pointsInImage(imageSize:size).reduce(CGRect.null) { $0.union(CGRect(origin:$1,size:.zero)) }
    }
    let l = rect(left), r = rect(right)
    let eyes = CGPoint(x:(l.midX+r.midX)/2,y:(l.midY+r.midY)/2)
    let chin = rect(contour).minY
    let distance = eyes.y-chin
    guard distance > 45, l.width > 0, r.width > 0 else { return nil }
    let open = min(l.height/l.width,r.height/r.width)
    let yaw = abs(face.yaw?.doubleValue ?? 0)
    let roll = abs(face.roll?.doubleValue ?? 0)
    let quality = VNDetectFaceCaptureQualityRequest()
    quality.inputFaceObservations = [face]
    try handler.perform([quality])
    let q = Double(quality.results?.first?.faceCaptureQuality ?? 0)
    if automatic && (open < 0.16 || yaw > 0.45 || roll > 0.35 || distance < 95 || q < 0.22) { return nil }
    let mouth = marks.innerLips.map { rect($0).height/distance } ?? 0
    let score = q + min(0.35,open)*0.5 - yaw*0.32 - roll*0.24 - mouth*0.65
    return Candidate(image:image,seconds:time,score:score,eyes:eyes,chin:chin)
}

func select() throws -> Candidate? {
    if args[3] == "photo" {
        guard let img = CIImage(contentsOf:input,options:[.applyOrientationProperty:true]) else { return nil }
        return try evaluate(img.transformed(by:CGAffineTransform(translationX:-img.extent.minX,y:-img.extent.minY)),0,automatic:false)
    }
    let asset = AVURLAsset(url:input)
    let duration = asset.duration.seconds
    guard duration.isFinite, duration > 0 else { return nil }
    let generator = AVAssetImageGenerator(asset:asset)
    generator.appliesPreferredTrackTransform = true
    generator.requestedTimeToleranceBefore = .zero
    generator.requestedTimeToleranceAfter = .zero
    let fixed = Double(args[3])
    let count = fixed == nil ? min(40,max(1,Int(duration*2))) : 1
    var best: Candidate?
    for index in 0..<count {
        try autoreleasepool {
            let seconds = fixed ?? (Double(index)+0.5)*duration/Double(count)
            guard seconds >= 0, seconds < duration else { return }
            var actual = CMTime.zero
            guard let frame = try? generator.copyCGImage(at:CMTime(seconds:seconds,preferredTimescale:600),actualTime:&actual) else { return }
            if let c = try evaluate(CIImage(cgImage:frame),actual.seconds,automatic:fixed == nil),
               c.score > (best?.score ?? -.infinity) { best = c }
        }
    }
    return best
}

func export(_ c: Candidate) throws {
    let handler = VNImageRequestHandler(ciImage:c.image)
    let request = VNGenerateForegroundInstanceMaskRequest()
    try handler.perform([request])
    guard let result = request.results?.first, !result.allInstances.isEmpty else { exit(3) }
    // Select the foreground instance at the nose, excluding unrelated objects.
    let ids = result.instanceMask
    CVPixelBufferLockBaseAddress(ids,.readOnly)
    let x = Int(c.eyes.x/c.image.extent.width*CGFloat(CVPixelBufferGetWidth(ids)))
    let noseY = c.eyes.y - (c.eyes.y-c.chin)*0.35
    let y = Int((1-noseY/c.image.extent.height)*CGFloat(CVPixelBufferGetHeight(ids)))
    guard x >= 0, x < CVPixelBufferGetWidth(ids), y >= 0, y < CVPixelBufferGetHeight(ids),
          let buffer = CVPixelBufferGetBaseAddress(ids) else { exit(3) }
    let id = Int(buffer.load(fromByteOffset:y*CVPixelBufferGetBytesPerRow(ids)+x,as:UInt8.self))
    CVPixelBufferUnlockBaseAddress(ids,.readOnly)
    guard result.allInstances.contains(id) else { exit(3) }
    let mask = try result.generateScaledMaskForImage(forInstances:IndexSet(integer:id),from:handler)
    let matte = CIImage(cvPixelBuffer:mask).applyingFilter("CIMorphologyMinimum",parameters:["inputRadius":1.2]).applyingGaussianBlur(sigma:0.8)
    let person = c.image.applyingFilter("CIBlendWithMask",parameters:[kCIInputMaskImageKey:matte,kCIInputBackgroundImageKey:CIImage.empty()]).cropped(to:c.image.extent)
    // Align eye line and chin in the 1080-wide design, independent of video size.
    let scale = 433/(c.eyes.y-c.chin)
    let transform = CGAffineTransform(a:scale,b:0,c:0,d:scale,tx:540-c.eyes.x*scale,ty:730-c.eyes.y*scale)
    let cutout = person.transformed(by:transform).cropped(to:CGRect(x:0,y:0,width:1080,height:1350))
    try context.writePNGRepresentation(of:cutout,to:dest.appendingPathComponent("cutout.png"),format:.RGBA8,colorSpace:rgb)
    try context.writePNGRepresentation(of:c.image,to:dest.appendingPathComponent("frame.png"),format:.RGBA8,colorSpace:rgb)
    print(c.seconds)
}

do {
    guard let chosen = try select() else { exit(2) }
    try export(chosen)
} catch {
    fputs("Vision: \(error.localizedDescription)\n",stderr)
    exit(3)
}
