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
if [ "$(uname -sm)" != "Darwin arm64" ]; then
  echo '需要 Apple Silicon Mac，请使用原生 arm64 终端运行。' >&2
  exit 1
fi
macos=$(sw_vers -productVersion)
if [ "${macos%%.*}" -lt 15 ]; then
  echo "当前系统为 macOS ${macos}，VideoMind 需要 macOS 15 或更高版本。" >&2
  exit 1
fi
if "$plan"; then
  echo "项目 $PWD  模式 ${1:---all}  系统 macOS $macos arm64"
  echo "环境 $PWD/.venv  缓存 $PWD/.cache"
  echo '转写模型约 1.5 GiB，首次下载和合并另需临时空间。'
  df -h .
  if [ "${1:---all}" != --summary ]; then
    xcrun --find swift 2>/dev/null || echo '自动选帧和抠图需要 Swift，可用 xcode-select --install 安装命令行工具，无需完整 Xcode。'
    echo '优先使用 Chrome，缺失时首次渲染或登录下载项目专用 Chromium。'
  fi
  if [ "${1:---all}" = --all ]; then echo '附加抖音主页组件安装在 tools/'; fi
fi
uv_version=0.11.15
uv_target=uv-aarch64-apple-darwin
uv_archive_sha=7e5b336108f8576eda1939920ca0a805b4a9a3c3d3eb2f6140e38b7092fbe4f3
uv_binary_sha=33665b2ef574843dcc48a0f73a1ebe48a1bf863b7c9000856ab57fa442042ee4
uv_dir="$PWD/.cache/uv-bin"
verify_uv() {
  [ -x "$1" ] && [ "$(shasum -a 256 < "$1")" = "$uv_binary_sha  -" ]
}
install_uv() (
  mkdir -p "$uv_dir"
  stage=$(mktemp -d "$uv_dir/.install.XXXXXXXX")
  trap 'rm -rf "$stage"' EXIT
  cd "$stage"
  curl -q -fsSL --retry 2 --proto '=https' "https://github.com/astral-sh/uv/releases/download/$uv_version/$uv_target.tar.gz" -o uv.tar.gz
  echo "$uv_archive_sha  uv.tar.gz" | shasum -a 256 -c -
  tar -xzf uv.tar.gz "$uv_target/uv"
  verify_uv "$uv_target/uv" || { echo 'uv 程序校验失败，已停止安装。' >&2; exit 1; }
  mv -f "$uv_target/uv" "$uv_cmd"
)
uv_cmd=$(type -P uv || true)
if [ -n "$uv_cmd" ] &&
   "$uv_cmd" python find --help 2>/dev/null | grep -q -- '--resolve-links' &&
   "$uv_cmd" python install --help 2>/dev/null | grep -q -- '--no-bin'; then
  echo "复用本机 uv  $uv_cmd"
else
  echo '未找到支持所需参数的本机 uv，使用项目备用版。'
  uv_cmd="$uv_dir/uv"
fi
if [ "$uv_cmd" = "$uv_dir/uv" ] && ! verify_uv "$uv_cmd"; then
  echo "将从 GitHub 下载并校验 uv ${uv_version}（约 19 MiB），安装到 $uv_dir"
  if "$plan"; then
    echo '正式安装时优先复用 CPython 3.12.x，缺失时由 uv 下载到用户的共享解释器目录。'
    exit 0
  fi
  install_uv
fi
"$uv_cmd" --version
find_python() {
  "$uv_cmd" python find --system --offline --no-cache --resolve-links "$@" cpython@3.12
}
python_path=$(find_python 2>/dev/null) || python_path=""
# Reuse an earlier project-local installation before downloading another interpreter.
if [ -z "$python_path" ] && [ -d "$PWD/.cache/python" ]; then
  python_path=$(UV_PYTHON_INSTALL_DIR="$PWD/.cache/python" find_python --managed-python 2>/dev/null) || python_path=""
fi
if [ -n "$python_path" ]; then
  echo "复用 $("$python_path" --version)  $python_path"
else
  python_dir=$("$uv_cmd" python dir --offline --no-cache)
  echo "安装时将下载 CPython 3.12 到 ${python_dir}，不修改系统默认 Python。"
  if ! "$plan"; then
    UV_PYTHON_DOWNLOADS=manual "$uv_cmd" python install --no-bin cpython@3.12
    python_path=$(find_python --managed-python)
  fi
fi
if "$plan"; then exit 0; fi
echo '首次安装需下载约 1.5 GiB 权重，另需运行环境和临时空间。'
"$uv_cmd" sync --locked --inexact --python "$python_path" "${extras[@]}"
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
test -x tools/dl-env/bin/python || "$uv_cmd" venv tools/dl-env --python "$python_path"
"$uv_cmd" pip sync --python tools/dl-env/bin/python --require-hashes downloader.lock
