#!/data/data/com.termux/files/usr/bin/bash
# FLASH Termux Node.js installer
# Installs the Termux-packaged Node.js LTS runtime and verifies npm.

set -Eeuo pipefail

APP_NAME='FLASH // Termux Node.js Installer'
VERSION='1.0.0'
SKIP_UPDATE=0

info() { printf '[FLASH][INFO] %s\n' "$*"; }
ok()   { printf '[FLASH][ OK ] %s\n' "$*"; }
warn() { printf '[FLASH][WARN] %s\n' "$*" >&2; }
fail() { printf '[FLASH][ERROR] %s\n' "$*" >&2; exit 1; }

usage() {
    cat <<USAGE
$APP_NAME v$VERSION

Install Node.js LTS and npm directly inside Termux.

Usage:
  bash install-nodejs-termux.sh [options]

Options:
  --skip-update  Do not refresh Termux package indexes before installation.
  --help, -h     Show this help.

The installer prefers the official Termux nodejs-lts package. It falls
back to nodejs only if the LTS package cannot be installed. It installs
the separate npm package only when the npm command is missing.

No root privileges, desktop Linux package manager, or full package upgrade is used.
USAGE
}

parse_args() {
    while (($#)); do
        case "$1" in
            --skip-update) SKIP_UPDATE=1 ;;
            --help|-h) usage; exit 0 ;;
            *) fail "Unknown option: $1 (use --help)." ;;
        esac
        shift
    done
}

require_termux() {
    command -v pkg >/dev/null 2>&1 || fail "Termux pkg was not found. Run this script inside the Termux app."
    [[ -n "${PREFIX:-}" && "$PREFIX" == */files/usr ]] ||
        fail "The PREFIX environment does not look like a Termux installation."
    [[ -d "$PREFIX" ]] || fail "Termux PREFIX does not exist: $PREFIX"
}

install_nodejs() {
    if command -v node >/dev/null 2>&1; then
        info "Node.js is already available; preserving the installed version."
        return 0
    fi

    info "Installing the official Termux Node.js LTS package..."
    if pkg install -y nodejs-lts; then
        hash -r
    else
        warn "nodejs-lts could not be installed; trying the Termux nodejs package."
        pkg install -y nodejs || fail "Could not install Node.js. Check the Termux repositories and network, then retry."
        hash -r
    fi

    command -v node >/dev/null 2>&1 || fail "The package manager finished, but the node command is still unavailable."
}

install_npm() {
    if command -v npm >/dev/null 2>&1; then
        info "npm is already available."
        return 0
    fi

    info "npm is missing; installing the separate Termux npm package..."
    pkg install -y npm || fail "Could not install npm. Check the Termux repositories and retry."
    hash -r
    command -v npm >/dev/null 2>&1 || fail "The package manager finished, but the npm command is still unavailable."
}

main() {
    parse_args "$@"
    require_termux

    printf '%s\n' '============================================================'
    printf '%s\n' "$APP_NAME v$VERSION"
    printf '%s\n' '============================================================'

    if (( ! SKIP_UPDATE )); then
        info "Refreshing Termux package indexes (no full package upgrade)..."
        pkg update -y || fail "Termux package index refresh failed. Check your repository/network and retry."
    fi

    install_nodejs
    install_npm

    local node_version npm_version
    node_version="$(node --version 2>/dev/null)" || fail "Node.js was found but could not report its version."
    npm_version="$(npm --version 2>/dev/null)" || fail "npm was found but could not report its version."
    [[ -n "$node_version" ]] || fail "Node.js returned an empty version."
    [[ -n "$npm_version" ]] || fail "npm returned an empty version."

    node -e 'if (!process.versions.node) process.exit(1);' ||
        fail "Node.js runtime execution test failed."

    ok "Node.js: $node_version"
    ok "npm: $npm_version"
    ok "Node.js runtime test: SUCCESS"
    info "Node executable: $(command -v node)"
    info "npm executable:  $(command -v npm)"
    printf '%s\n' '============================================================'
    ok "Installation and verification completed."
}

main "$@"
