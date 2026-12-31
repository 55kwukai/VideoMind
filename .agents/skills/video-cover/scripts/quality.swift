import AVFoundation
import Vision

// Measure on a common grid. Keep the face interior away from hair and background.
func measure(_ image: CGImage, _ box: CGRect, _ width: Int) -> [String: Double]? {
    let rect = CGRect(x: box.minX * CGFloat(image.width), y: (1-box.maxY) * CGFloat(image.height),
                      width: box.width * CGFloat(image.width), height: box.height * CGFloat(image.height))
    guard let crop = image.cropping(to: rect.integral) else { return nil }
    let h = min(width*3, max(8, width*crop.height/crop.width))
    guard let ctx = CGContext(data:nil,width:width,height:h,bitsPerComponent:8,bytesPerRow:width,
                              space:CGColorSpaceCreateDeviceGray(),bitmapInfo:0) else { return nil }
    ctx.interpolationQuality = .high
    ctx.draw(crop,in:CGRect(x:0,y:0,width:width,height:h))
    let p = ctx.data!.assumingMemoryBound(to:UInt8.self)
    var sum=0.0, square=0.0, lap=0.0, lap2=0.0, grad=0.0, clipped=0.0
    for y in 1..<(h-1) {
        for x in 1..<(width-1) {
            let i = y*width+x
            let c = Double(p[i]), a = Double(p[i-width]), b = Double(p[i+width])
            let l = Double(p[i-1]), r = Double(p[i+1])
            let d1 = Double(p[i+width+1])-Double(p[i-width-1])
            let d2 = Double(p[i-width+1])-Double(p[i+width-1])
            let gx = 2*(r-l)+d1+d2, gy = 2*(b-a)+d1-d2
            let v = 4*c-a-b-l-r
            lap += v
            lap2 += v*v
            grad += gx*gx+gy*gy
            sum += c
            square += c*c
            if c < 6 || c > 249 { clipped += 1 }
        }
    }
    let n = Double((width-2)*(h-2)), mean=sum/n
    return ["lap":sqrt(max(0,lap2/n-pow(lap/n,2))),"gradient":sqrt(grad/n),
            "mean":mean,"contrast":sqrt(max(0,square/n-mean*mean)),"clip":clipped/n]
}

// Rotate distances into the eye axis. Missing landmarks stay unknown.
func openness(_ region: VNFaceLandmarkRegion2D?, _ size: CGSize) -> Double? {
    guard let pts = region?.pointsInImage(imageSize:size), pts.count >= 6 else { return nil }
    let a=pts[0], b=pts[pts.count/2], dx=b.x-a.x, dy=b.y-a.y
    let span = dx*dx+dy*dy
    guard span > 4 else { return nil }
    let heights = pts.map { ($0.y-a.y)*dx - ($0.x-a.x)*dy }
    return (heights.max()! - heights.min()!)/span
}

func describe(_ face: VNFaceObservation, _ image: CGImage) -> [String:Double]? {
    let box=face.boundingBox, size=CGSize(width:image.width,height:image.height)
    guard var data=measure(image,box.insetBy(dx:box.width*0.14,dy:box.height*0.12),112) else { return nil }
    data["quality"]=face.faceCaptureQuality.map { Double($0) }
    data["height"]=box.height
    data["edge"]=min(box.minX,box.minY,1-box.maxX,1-box.maxY)
    data["yaw"]=face.yaw?.doubleValue
    data["roll"]=face.roll?.doubleValue
    data["pitch"]=face.pitch?.doubleValue
    let marks=face.landmarks
    data["left"]=openness(marks?.leftEye,size)
    data["right"]=openness(marks?.rightEye,size)
    if let pts=marks?.innerLips?.pointsInImage(imageSize:size), !pts.isEmpty {
        let ys=pts.map { $0.y }
        data["mouth"]=(ys.max()!-ys.min()!)/(box.height*size.height)
    }
    return data
}

let args=CommandLine.arguments
let asset=AVURLAsset(url:URL(fileURLWithPath:args[1]))
let grab=AVAssetImageGenerator(asset:asset)
grab.appliesPreferredTrackTransform=true
grab.requestedTimeToleranceBefore = .zero
grab.requestedTimeToleranceAfter = .zero
if args[2] == "preview" { grab.maximumSize=CGSize(width:800,height:800) }
var seen=Set<Double>()
let times=args.dropFirst(3).compactMap { Double($0) }.map { NSValue(time:CMTime(seconds:$0,preferredTimescale:600)) }
let group=DispatchGroup()
let lock=NSLock()
for _ in times { group.enter() }
grab.generateCGImagesAsynchronously(forTimes:times) { time,image,actual,_,_ in
    lock.lock()
    defer { lock.unlock(); group.leave() }
    autoreleasepool {
        let stamp=time.seconds
        guard let image=image, actual.seconds.isFinite, seen.insert(actual.seconds).inserted else { return }
        let request=VNDetectFaceLandmarksRequest()
        let handler=VNImageRequestHandler(cgImage:image)
        guard (try? handler.perform([request])) != nil else { return }
        let faces=(request.results ?? []).filter { $0.boundingBox.height >= 0.105 }
            .sorted { $0.boundingBox.height > $1.boundingBox.height }
        var row:[String:Any]=["seconds":stamp,"pts":actual.seconds]
        if faces.isEmpty {
            guard let scene=measure(image,CGRect(x:0,y:0,width:1,height:1),240),
                  let center=measure(image,CGRect(x:0.2,y:0.2,width:0.6,height:0.6),160) else { return }
            row["scene"]=scene
            row["center"]=center
            row["faces"]=[[String:Double]]()
        } else {
            let main=Array(faces.prefix(2))
            let quality=VNDetectFaceCaptureQualityRequest()
            quality.inputFaceObservations=main
            if args[2]=="full" { try? handler.perform([quality]) }
            let details=(quality.results ?? main).compactMap { describe($0,image) }
            guard details.count==main.count else { return }
            row["faces"]=details
        }
        if let data=try? JSONSerialization.data(withJSONObject:row) {
            print(String(decoding:data,as:UTF8.self))
        }
    }
}
group.wait()
