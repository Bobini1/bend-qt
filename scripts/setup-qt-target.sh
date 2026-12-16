#!/usr/bin/env bash
# Native toolchain for building and checking bundled Qt packages.
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
target="${1:?usage: setup-qt-target.sh TARGET}"
host="$(PYTHONPATH="$root/generator" python3 -c 'from package_target import host; print(host())')"
if [[ "$target" != "$host" ]]; then
    echo "Expected a native $target runner, got $host" >&2
    exit 1
fi

qt_version=6.12.0
cache="${BEND_QT_GENERATOR_CACHE:-$HOME/.cache/bend-qt-generator}"
pyside="$cache/pyside-setup"
build="$cache/build-$target"
mkdir -p "$cache"
bash "$root/scripts/install-ci-bend.sh"

case "$target" in
  linux-*)
    if [[ "${GITHUB_ACTIONS:-}" == true ]]; then
        bash "$root/scripts/ci-apt-install.sh"
    fi
    if [[ "$target" == linux-arm64 ]]; then
        qt_host=linux_arm64; qt_arch=linux_gcc_arm64; kit=gcc_arm64
    else
        qt_host=linux; qt_arch=linux_gcc_64; kit=gcc_64
    fi
    cxx=clang++-19
    platform_flags=()
    ;;
  macos-*)
    qt_host=mac; qt_arch=clang_64; kit=macos
    export BQT_QT_ARCHIVES="${BQT_QT_ARCHIVES:-$cache/installer-archives/$qt_version/$qt_arch}"
    cxx=/usr/bin/clang++
    if [[ "$target" == macos-arm64 ]]; then
        if ! brew list --versions llvm@19 >/dev/null; then brew install llvm@19; fi
        llvm="$(brew --prefix llvm@19)"
    else
        # The LLVM 19 Homebrew formula has no Intel macOS bottle. Use LLVM's
        # release archive and the SHA-256 from its upstream release attestation.
        prefix=LLVM-19.1.7-macOS-X64
        llvm="$cache/$prefix"
        if [[ ! -x "$llvm/bin/llvm-config" ]]; then
            stage="$(mktemp -d "$cache/llvm-intel.XXXXXXXX")"
            trap 'rm -rf -- "$stage"' EXIT
            curl --proto '=https' --tlsv1.2 --retry 3 -fsSL \
              "https://github.com/llvm/llvm-project/releases/download/llvmorg-19.1.7/$prefix.tar.xz" -o "$stage/llvm.tar.xz"
            printf '%s  %s\n' 49405e75fbe7ad6f8139a33f59ec8c5112b75b3027405c7b92d19f4c6f02c78a "$stage/llvm.tar.xz" | shasum -a 256 -c -
            mkdir "$stage/kit"
            tar -xJf "$stage/llvm.tar.xz" -C "$stage/kit" --strip-components=1 \
                "$prefix/include/clang-c" "$prefix/lib/clang/19/include" "$prefix/lib/libclang.dylib" \
                "$prefix/bin/llvm-config" "$prefix/bin/llvm-nm" "$prefix/bin/llvm-otool" \
                "$prefix/bin/llvm-objdump" "$prefix/bin/llvm-objcopy"
            mv "$stage/kit" "$llvm"
            rm "$stage/llvm.tar.xz"
        fi
    fi
    command -v ninja >/dev/null || brew install ninja
    platform_flags=(-DCMAKE_MACOSX_BUNDLE=OFF "-DCMAKE_OSX_ARCHITECTURES=$(uname -m)"
                    "-DCLANG_INCLUDE_DIRS=$llvm/include" "-DCLANG_LIBRARY=$llvm/lib/libclang.dylib"
                    "-DLLVM_CONFIG=$llvm/bin/llvm-config")
    ;;
esac

qt="$cache/Qt/$qt_version/$kit"
tools="$cache/venv"
if [[ ! -x "$tools/bin/python" ]]; then
    python3 -m venv "$tools"
fi
"$tools/bin/python" -m pip install 'aqtinstall==3.3.0' 'reuse==5.1.1'
bash "$root/scripts/setup-qt-modules.sh" "$tools/bin/aqt" "$qt_host" "$qt_arch" "$qt"
if [[ "$qt_host" == linux* ]]; then
    bash "$root/scripts/setup-qt-webview-backend.sh" "$qt"
fi
if [[ ! -d "$pyside/.git" ]]; then
    git clone --depth 1 --branch "v$qt_version" https://github.com/pyside/pyside-setup.git "$pyside"
fi
# The extractor's CMakeLists verifies the exact Shiboken commit against qt_targets.json.
"$qt/bin/qt-cmake" -S "$root/generator" -B "$build" -G Ninja \
    "-DSHIBOKEN_SOURCE=$pyside" "-DBQT_QT_VERSION=$qt_version" -DCMAKE_BUILD_TYPE=Release \
    "-DCMAKE_CXX_COMPILER=$cxx" "${platform_flags[@]}"
cmake --build "$build" --parallel 3
test -x "$build/bend-qt-extract"

if [[ -n "${GITHUB_ENV:-}" ]]; then
    {
        echo "BQT_QT_PREFIX=$qt"
        echo "BQT_EXTRACTOR=$build/bend-qt-extract"
        echo "BQT_PYSIDE_SOURCE=$pyside"
        echo "BQT_RELEASE_PYTHON=$tools/bin/python"
        if [[ "$target" == macos-* ]]; then
            echo "BQT_QT_ARCHIVES=$BQT_QT_ARCHIVES"
            echo "BQT_LIBCLANG=$llvm/lib/libclang.dylib"
        else
            echo "CC=clang-19"
        fi
    } >> "$GITHUB_ENV"
fi
printf 'Qt kit: %s\nExtractor: %s\n' "$qt" "$build/bend-qt-extract"
