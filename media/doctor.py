import platform
import subprocess
from importlib.metadata import version, PackageNotFoundError
from engine import DATA, MODEL, ROOT

def check(feature):
    print('内部归档', DATA)
    problems = []
    if (platform.system(), platform.machine()) != ('Darwin','arm64'):
        problems.append('本地转写需要 Apple Silicon Mac')
    elif int(platform.mac_ver()[0].split('.')[0]) < 15:
        problems.append('本地转写需要 macOS 15 或更高版本')
    packages = ['imageio-ffmpeg', 'mlx-whisper']
    if feature == 'cover':
        packages.append('playwright')
        from cover_browser import system_chrome, CACHE
        print('浏览器',system_chrome() or f'使用项目 Chromium（缺失时自动下载至 {CACHE}）')
        try:
            subprocess.run(['xcrun', '--find', 'swift'], check=True, capture_output=True)
            subprocess.run(['swift', '-module-cache-path', ROOT/'.cache/swift', '-e',
                            'import AVFoundation; import Vision; import CoreImage; _ = VNGenerateForegroundInstanceMaskRequest()'],
                           check=True, capture_output=True, timeout=90)
            print('Swift 和 Vision 加载成功')
        except (OSError, subprocess.SubprocessError):
            print('警告：自动选帧和人像抠图未就绪，请检查或更新 Apple 命令行工具。纯文字封面仍可用。')
    for package in packages:
        try:
            print(package, version(package))
        except PackageNotFoundError:
            problems.append(f'缺少 {package}')
    weights = MODEL/'weights.safetensors'
    if not (MODEL/'config.json').is_file() or not weights.is_file() or weights.stat().st_size != 1613977612:
        problems.append('默认转写模型未就绪')
    print('抖音主页', '已安装' if (ROOT/'tools/dl-env/bin/python').exists() else '可选，运行 ./setup.sh --all 安装')
    if problems:
        raise SystemExit('\n'.join(problems + [f'请核对环境并运行 ./setup.sh --{feature}']))
