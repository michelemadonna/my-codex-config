#!/usr/bin/env bash
set -euo pipefail

root=$(cd -P -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
runtime="$root/runtime"
system=$(uname -s)
machine=$(uname -m)
system_deps=false
dry=false
use_installed=false
args=()
while (($#)); do
    case "$1" in
        --help|-h)
            cat <<'HELP'
Usage: harness/install.sh [--dry-run] [--system-deps] [--zshrc PATH] [--use-installed]

Install on macOS Intel, macOS Apple Silicon or Ubuntu (amd64/arm64).
--system-deps    Allow apt or Homebrew to install missing system prerequisites.
--dry-run        Show the target and plan without downloads or writes.
--use-installed  Use existing tools and skip all dependency installation.
--zshrc PATH     Also update the profile aliases in an existing Zsh file.
HELP
            exit 0 ;;
        --dry-run) dry=true; args+=("$1") ;;
        --system-deps) system_deps=true ;;
        --use-installed) use_installed=true; args+=("$1") ;;
        --zshrc)
            (($# >= 2)) || { printf '%s\n' '--zshrc requires a path' >&2; exit 2; }
            args+=("$1" "$2")
            shift ;;
        *) printf 'Unknown option: %s\n' "$1" >&2; exit 2 ;;
    esac
    shift
done

if [[ $system == Darwin && $machine == x86_64 ]] &&
    [[ $(sysctl -n hw.optional.arm64 2>/dev/null || true) == 1 ]]; then
    # Prefer native ARM builds even when the calling terminal runs under Rosetta.
    bootstrap_flags=()
    $system_deps && bootstrap_flags+=(--system-deps)
    exec arch -arm64 /bin/bash "$root/install.sh" ${bootstrap_flags[@]+"${bootstrap_flags[@]}"} ${args[@]+"${args[@]}"}
fi

case "$system/$machine" in
    Darwin/x86_64)
        target=macos-intel
        uv_target=x86_64-apple-darwin
        uv_sha=3d03adbdd9f943190a6cc21042396d084f5389a2f2fdeea947616ed8f39d90f5 ;;
    Darwin/arm64)
        target=macos-apple-silicon
        uv_target=aarch64-apple-darwin
        uv_sha=9e859ab62a9ad9a37ad8f33bb6982fd1529f1d6cd166355b77eb30fec703a5e5 ;;
    Linux/x86_64)
        target=ubuntu-amd64
        uv_target=x86_64-unknown-linux-gnu
        uv_sha=f5721ccf97321af0b405ca7d615a830a332848e3dfb293bcd93e95c829ab37a9 ;;
    Linux/aarch64|Linux/arm64)
        target=ubuntu-arm64
        uv_target=aarch64-unknown-linux-gnu
        uv_sha=0fde2c32458c8679c6abfd391a99a3c313527d777859ac2331aa9882bff0aa9e ;;
    *) printf 'Unsupported platform: %s %s\n' "$system" "$machine" >&2; exit 1 ;;
esac
if [[ $system == Linux ]] && ! grep -Eq '^ID="?ubuntu"?$' /etc/os-release; then
    printf '%s\n' 'This installer supports Ubuntu on Linux.' >&2
    exit 1
fi

printf 'Target: %s\n' "$target"
if $dry; then
    if $use_installed; then
        printf '%s\n' 'Reuse existing prerequisites and harness tools without installing dependencies.'
    else
        printf '%s\n' 'Reuse compatible local tools. Provision managed Python, Node.js and Codex CLI when needed.'
    fi
    printf '%s\n' 'Install the harness, register its MCP servers, and preserve existing configuration.'
    if $system_deps; then printf '%s\n' 'Install missing system prerequisites via apt or Homebrew.'; fi
    exit 0
fi
if [[ $EUID == 0 ]]; then
    printf '%s\n' 'Run the installer as the user who will use Codex. --system-deps can elevate apt on Ubuntu.' >&2
    exit 1
fi

if ! $use_installed && [[ $system == Linux ]]; then
    packages=()
    command -v curl >/dev/null || packages+=(curl)
    command -v git >/dev/null || packages+=(git)
    [[ -s /etc/ssl/certs/ca-certificates.crt ]] || packages+=(ca-certificates)
    if [[ $(dpkg-query -W -f='${db:Status-Status}' libatomic1 2>/dev/null || true) != installed ]]; then
        packages+=(libatomic1)
    fi
    if [[ ${packages[0]+present} ]]; then
        if ! $system_deps; then
            printf 'Missing apt prerequisites: %s. Rerun with --system-deps.\n' "${packages[*]}" >&2
            exit 1
        fi
        sudo apt-get update
        sudo apt-get install -y --no-install-recommends "${packages[@]}"
    fi
fi
if ! $use_installed && [[ $target == macos-intel && ! -x "$runtime/bin/serena" ]]; then
    if ! xcrun --find clang >/dev/null 2>&1; then
        printf '%s\n' 'Install the Xcode Command Line Tools with xcode-select --install, then rerun.' >&2
        exit 1
    fi
    if ! command -v cargo >/dev/null || ! command -v rustc >/dev/null ||
        ! command -v pkg-config >/dev/null || ! pkg-config --exists openssl; then
        if ! $system_deps || ! command -v brew >/dev/null; then
            printf '%s\n' 'The Intel Serena build needs Rust, pkgconf and OpenSSL. Install with Homebrew or rerun with --system-deps.' >&2
            exit 1
        fi
        brew install rust pkgconf openssl@3
        openssl_prefix=$(brew --prefix openssl@3)
        export PKG_CONFIG_PATH="$openssl_prefix/lib/pkgconfig${PKG_CONFIG_PATH:+:$PKG_CONFIG_PATH}"
    fi
fi

export PATH="$runtime/bin:$PATH"
if [[ -x "$runtime/bootstrap/python3" ]]; then
    python="$runtime/bootstrap/python3"
elif python3 -c 'import platform, sys, tomllib; assert sys.version_info >= (3, 11); assert platform.machine() == sys.argv[1]' "$machine" >/dev/null 2>&1; then
    python=python3
elif $use_installed; then
    printf '%s\n' 'Python 3.11+ is required with --use-installed.' >&2
    exit 1
else
    uv_version=0.13.13
    mkdir -p "$runtime/bin" "$runtime/bootstrap"
    if [[ ! -x "$runtime/bin/uv" ]]; then
        temp=$(mktemp -d)
        trap 'rm -rf -- "$temp"' EXIT
        uv_archive="uv-$uv_target.tar.gz"
        curl -fsSL --retry 2 -o "$temp/$uv_archive" \
            "https://github.com/astral-sh/uv/releases/download/$uv_version/$uv_archive"
        printf '%s  %s\n' "$uv_sha" "$temp/$uv_archive" | shasum -a 256 -c - 2>/dev/null ||
            printf '%s  %s\n' "$uv_sha" "$temp/$uv_archive" | sha256sum -c -
        tar -xzf "$temp/$uv_archive" -C "$temp" "uv-$uv_target/uv"
        mv "$temp/uv-$uv_target/uv" "$runtime/bin/uv"
        rm -rf -- "$temp"
        trap - EXIT
    fi
    export UV_CACHE_DIR="$runtime/uv-cache" UV_PYTHON_INSTALL_DIR="$runtime/python"
    "$runtime/bin/uv" python install --no-bin 3.14
    python=$("$runtime/bin/uv" python find --managed-python 3.14)
    ln -s "$python" "$runtime/bootstrap/python3"
fi

exec "$python" -u "$root/harness.py" install --bootstrap ${args[@]+"${args[@]}"}
