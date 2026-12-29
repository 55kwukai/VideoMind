#!/bin/bash
set -e
cd "$(dirname "$0")"
export UV_PROJECT_ENVIRONMENT="$PWD/.venv"
export UV_CACHE_DIR="$PWD/.cache/uv" UV_PYTHON_DOWNLOADS=never
export UV_DEFAULT_INDEX=https://pypi.org/simple
usage() { echo '用法 ./setup.sh [--plan] [--summary | --cover | --all]'; }
plan=false
if [ "${1:-}" = --plan ]; then plan=true; shift; fi
case "${1:---all}" in
  --help|-h) usage; exit 0 ;;
  --summary) extras=() ;;
  --cover|--all) extras=(--extra cover) ;;
  *) usage; exit 2 ;;
esac
if [ "$#" -gt 1 ]; then usage; exit 2; fi
if "$plan"; then
  echo "项目 $PWD  模式 ${1:---all}  系统 $(uname -sm)"
  echo "环境 $PWD/.venv  缓存 $PWD/.cache"
  echo '转写模型约 1.5 GiB，首次下载和合并另需临时空间。'
  df -h .
  if [ "${1:---all}" != --summary ]; then
    xcode-select -p 2>/dev/null || echo '请检查 Swift 命令行工具'
    echo '优先使用 Chrome，缺失时首次渲染或登录下载项目专用 Chromium。'
  fi
  if [ "${1:---all}" = --all ]; then echo '附加抖音主页组件安装在 tools/'; fi
fi
if [ "$(uname -sm)" != "Darwin arm64" ]; then echo '需要 Apple Silicon Mac'; exit 1; fi
command -v uv >/dev/null || { echo '请先安装 uv 和 Python 3.12.13'; exit 1; }
if "$plan"; then
  uv --version
  uv python find --system --offline --no-cache 3.12.13 || { echo '未找到可用的 Python 3.12.13'; exit 1; }
  exit 0
fi
echo '首次安装需下载约 1.5 GiB 权重，另需运行环境和临时空间。'
uv sync --locked --inexact --python 3.12.13 "${extras[@]}"
.venv/bin/python model.py
if [ "${1:---all}" != --all ]; then exit 0; fi
mkdir -p tools
archive=.cache/downloader.tar.gz
if [ ! -f "$archive" ]; then
  curl -fsSL https://codeload.github.com/jiji262/douyin-downloader/tar.gz/4de26bb136282e078d3644449c5ec959853a7ab5 -o "$archive"
fi
echo "4c68d8eb37805793e586de880afe085c910cffac871807124fbac56992e769b0  $archive" | shasum -a 256 -c -
mkdir -p tools/downloader
tar -xzf "$archive" -C tools/downloader --strip-components=1
test -x tools/dl-env/bin/python || uv venv tools/dl-env --python 3.12.13
uv pip sync --python tools/dl-env/bin/python --require-hashes downloader.lock
