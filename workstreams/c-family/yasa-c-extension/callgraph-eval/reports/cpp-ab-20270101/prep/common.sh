set -eu
cd "$(dirname "$0")/.."
export PATH="/opt/homebrew/opt/llvm/bin:/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin"
export SDKROOT="$(xcrun --show-sdk-path)" PYTHONDONTWRITEBYTECODE=1
unset NODE_OPTIONS YASA_NATIVE_CLANG_EXTRACTOR TSX_TSCONFIG_PATH
