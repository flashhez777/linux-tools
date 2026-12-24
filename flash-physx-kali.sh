#!/usr/bin/env bash
# FLASH // NVIDIA PhysX SDK for Kali Linux
# FLASH_PHYSX_INSTALLER_V1
set -Eeuo pipefail

readonly UPSTREAM_URL="https://github.com/NVIDIA-Omniverse/PhysX.git"
readonly UPSTREAM_TAG="ovphysx-0.8.1"
readonly UPSTREAM_COMMIT="f87feb8a733d81fe168e427656bdcc11be104187"
readonly EXPECTED_PHYSX_VERSION="5.13.0"
readonly CACHE_ROOT="${XDG_CACHE_HOME:-$HOME/.cache}/flash-physx"
readonly LINK_ROOT="$HOME/.local/opt/flash-physx"
readonly CURRENT_LINK="$LINK_ROOT/current"
readonly CONFIG_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/flash-physx"
readonly CONFIG_FILE="$CONFIG_DIR/env.sh"
readonly APT_LOCK_TIMEOUT=600
readonly APT_UPDATE_RETRY_INTERVAL=5
readonly PCI_DEVICES_PATH="${FLASH_PHYSX_PCI_DEVICES_PATH:-/sys/bus/pci/devices}"

GPU_MODE="auto"
ACTION="install"
GPU_DEVICE="-1"
GPU_REASON=""
GPU_READY=0
CUDA_COMPILER=""
BUILD_JOBS=""

log()  { printf '[FLASH][INFO] %s\n' "$*"; }
warn() { printf '[FLASH][WARN] %s\n' "$*" >&2; }
fail() { printf '[FLASH][ERROR] %s\n' "$*" >&2; exit 1; }

usage() {
cat <<'USAGE'
FLASH // PhysX SDK for Kali Linux

Builds and installs NVIDIA PhysX SDK 5.13.0 for the current Linux user.
The CPU SDK works with NVIDIA, AMD and Intel systems, including systems
that use only integrated graphics. PhysX GPU simulation is NVIDIA CUDA-only
and is enabled only when its driver, toolkit and GPU requirements are met.

Usage:
  flash-physx-kali.sh [--gpu auto|on|off]
  flash-physx-kali.sh --cpu-only
  flash-physx-kali.sh --diagnose
  flash-physx-kali.sh --status
  flash-physx-kali.sh --uninstall
  flash-physx-kali.sh --help

Options:
  --gpu auto   Enable GPU build only when all upstream requirements are met
               (default).
  --gpu on     Require GPU support; stop if prerequisites are missing.
  --gpu off    Build CPU-only PhysX.
  --cpu-only   Alias for --gpu off.
  --diagnose   Read-only OS, CPU, CUDA, driver and GPU capability report.
  --status     Show the currently selected FLASH PhysX installation.
  --uninstall  Remove FLASH's current-install link and shell environment file.
               Downloaded source and build files are retained.
  --help       Show this help.

Install from GitHub as your normal desktop user (not with sudo):
  tmp="$(mktemp)" &&
  curl -fsSL --retry 3 https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-physx-kali.sh -o "$tmp" &&
  bash -n "$tmp" &&
  bash "$tmp"
  result=$?; rm -f -- "$tmp"; exit "$result"

GPU backend limitation and requirements:
  - CPU PhysX supports all detected graphics vendors (NVIDIA, AMD, Intel)
    and systems with integrated GPUs or no GPU.
  - The upstream PhysX GPU solver is CUDA-only; it is not a generic Vulkan
    compute backend and does not run on AMD or Intel GPUs.
  - Optional NVIDIA GPU simulation requires x86_64, compute capability 7.0+
    (Volta or newer), CUDA Toolkit 12.8+, and a compatible NVIDIA driver.

This installer does not install or replace NVIDIA display drivers, alter
kernel modules, overclock hardware, change boot settings, or reboot.
USAGE
}

check_os() {
    [[ -r /etc/os-release ]] || fail "Cannot read /etc/os-release."
    # shellcheck disable=SC1091
    . /etc/os-release
    case "${ID:-}" in
        kali|debian|ubuntu) ;;
        *)
            case " ${ID_LIKE:-} " in
                *debian*) ;;
                *) fail "Kali Linux or a Debian-family distribution is required. Detected: ${PRETTY_NAME:-unknown}." ;;
            esac
            ;;
    esac
}

version_ge() {
    local actual="$1" minimum="$2"
    dpkg --compare-versions "$actual" ge "$minimum"
}

read_glibc_version() {
    getconf GNU_LIBC_VERSION 2>/dev/null | awk '{print $2}'
}

detect_gpu_support() {
    GPU_READY=0
    GPU_DEVICE="-1"
    GPU_REASON=""

    if [[ "$(uname -m)" != "x86_64" ]]; then
        GPU_REASON="PhysX GPU builds are supported here only on x86_64 Linux."
        return 1
    fi
    if ! command -v nvidia-smi >/dev/null 2>&1; then
        GPU_REASON="nvidia-smi is unavailable; an NVIDIA driver/GPU was not detected."
        return 1
    fi
    CUDA_COMPILER="${CUDACXX:-nvcc}"
    if [[ "$CUDA_COMPILER" != */* ]]; then
        CUDA_COMPILER="$(command -v "$CUDA_COMPILER" 2>/dev/null || true)"
    fi
    if [[ -z "$CUDA_COMPILER" || ! -x "$CUDA_COMPILER" ]]; then
        GPU_REASON="CUDA Toolkit nvcc is not installed or CUDACXX does not point to an executable compiler."
        return 1
    fi

    local driver_cuda nvcc_version
    driver_cuda="$(nvidia-smi 2>/dev/null | sed -nE 's/.*CUDA Version: ([0-9]+\.[0-9]+).*/\1/p' | head -n 1)"
    nvcc_version="$("$CUDA_COMPILER" --version 2>/dev/null | sed -nE 's/.*release ([0-9]+\.[0-9]+).*/\1/p' | tail -n 1)"

    if [[ -z "$driver_cuda" ]] || ! version_ge "$driver_cuda" "12.8"; then
        GPU_REASON="The NVIDIA driver does not report CUDA 12.8 compatibility (reported: ${driver_cuda:-unknown})."
        return 1
    fi
    if [[ -z "$nvcc_version" ]] || ! version_ge "$nvcc_version" "12.8"; then
        GPU_REASON="CUDA Toolkit 12.8 or newer is required (nvcc reports: ${nvcc_version:-unavailable})."
        return 1
    fi

    local index=0 capability
    local found=0
    while IFS= read -r capability; do
        capability="${capability//[[:space:]]/}"
        if [[ "$capability" =~ ^[0-9]+([.][0-9]+)?$ ]] &&
           awk -v value="$capability" 'BEGIN { split(value, a, "."); exit !((a[1] + 0) >= 7) }'; then
            GPU_DEVICE="$index"
            found=1
            break
        fi
        index=$((index + 1))
    done < <(nvidia-smi --query-gpu=compute_cap --format=csv,noheader 2>/dev/null || true)

    if (( found == 0 )); then
        GPU_REASON="No detected NVIDIA GPU reports compute capability 7.0 (Volta) or newer."
        return 1
    fi

    GPU_READY=1
    GPU_REASON="Compatible NVIDIA GPU found at ordinal $GPU_DEVICE; driver CUDA $driver_cuda; toolkit $nvcc_version."
    return 0
}

detect_all_gpus() {
    local device vendor_id class bdf driver vendor_name model count=0
    printf '\nDetected display devices (PCI class 0x03; includes iGPU and dGPU):\n'
    for device in "$PCI_DEVICES_PATH"/*; do
        [[ -r "$device/vendor" && -r "$device/class" ]] || continue
        class="$(<"$device/class")"
        [[ "$class" == 0x03* ]] || continue
        vendor_id="$(<"$device/vendor")"
        bdf="$(basename -- "$device")"
        case "$vendor_id" in
            0x10de) vendor_name="NVIDIA" ;;
            0x1002) vendor_name="AMD" ;;
            0x8086) vendor_name="Intel" ;;
            *) vendor_name="Other ($vendor_id)" ;;
        esac
        driver="not bound"
        [[ -L "$device/driver" ]] && driver="$(basename -- "$(readlink -f -- "$device/driver")")"
        model=""
        if command -v lspci >/dev/null 2>&1; then
            model="$(lspci -D -s "$bdf" 2>/dev/null | sed -E 's/^[^ ]+ //' || true)"
        fi
        [[ -n "$model" ]] || model="PCI display controller"
        printf '  %s | %s | %s | driver: %s\n' "$bdf" "$vendor_name" "$model" "$driver"
        count=$((count + 1))
    done
    if (( count == 0 )); then
        printf '  No PCI display controllers detected. CPU PhysX remains available.\n'
    fi
    printf '  PhysX CPU simulation is independent of this graphics-vendor inventory.\n'
    printf '  PhysX GPU simulation in this upstream SDK is NVIDIA CUDA-only.\n'
}

diagnose() {
    printf '\nFLASH // PHYSX SYSTEM DIAGNOSTICS\n'
    if [[ -r /etc/os-release ]]; then
        # shellcheck disable=SC1091
        . /etc/os-release
        printf 'OS: %s\n' "${PRETTY_NAME:-unknown}"
    fi
    printf 'Kernel: %s\nArchitecture: %s\n' "$(uname -r)" "$(uname -m)"
    printf 'glibc: %s\n' "$(read_glibc_version || printf 'unavailable')"
    printf 'CPU threads: %s\n' "$(getconf _NPROCESSORS_ONLN 2>/dev/null || printf 'unknown')"
    if command -v lscpu >/dev/null 2>&1; then
        printf 'CPU model: '
        lscpu 2>/dev/null | awk -F: '/Model name/ {gsub(/^[ \t]+/, "", $2); print $2; exit}'
    fi
    printf '\nBuild tools:\n'
    for tool in git cmake clang gcc python3 make nvcc nvidia-smi; do
        if command -v "$tool" >/dev/null 2>&1; then
            printf '  %-12s %s\n' "$tool" "$(command -v "$tool")"
        else
            printf '  %-12s not found\n' "$tool"
        fi
    done
    detect_all_gpus
    printf '\nNVIDIA CUDA devices (for optional PhysX GPU simulation):\n'
    if command -v nvidia-smi >/dev/null 2>&1; then
        nvidia-smi --query-gpu=index,name,compute_cap,driver_version --format=csv 2>&1 || true
    else
        printf '  NVIDIA driver utility unavailable.\n'
    fi
    if detect_gpu_support; then
        printf '\nGPU PhysX: AVAILABLE\n%s\n' "$GPU_REASON"
    else
        printf '\nGPU PhysX: NOT AVAILABLE\n%s\n' "$GPU_REASON"
        printf 'CPU PhysX can still be built and used.\n'
    fi
}

show_status() {
    printf 'FLASH PhysX installation status\n'
    if [[ ! -L "$CURRENT_LINK" ]]; then
        printf 'Status: not installed (current link is absent).\n'
        [[ -f "$CONFIG_FILE" ]] && printf 'Environment file: %s\n' "$CONFIG_FILE"
        return 1
    fi
    local target
    target="$(readlink -f -- "$CURRENT_LINK" 2>/dev/null || true)"
    [[ -n "$target" && -d "$target" ]] || fail "The current PhysX link is broken: $CURRENT_LINK"
    printf 'Root: %s\n' "$target"
    if [[ -f "$target/FLASH-PHYSX-METADATA.txt" ]]; then
        cat "$target/FLASH-PHYSX-METADATA.txt"
    fi
    printf '\nCore library matches:\n'
    find "$target" -type f \( -name '*PhysXFoundation*' -o -name '*PhysXCommon*' -o -name '*PhysXGpu*.so*' \) -print 2>/dev/null | sed -n '1,30p'
    printf '\nEnvironment: %s\n' "$CONFIG_FILE"
    return 0
}

uninstall_flash_links() {
    [[ "$EUID" -ne 0 ]] || fail "Run --uninstall as the normal user, not with sudo."
    if [[ -L "$CURRENT_LINK" ]]; then
        rm -f -- "$CURRENT_LINK"
        log "Removed FLASH current-install symlink."
    elif [[ -e "$CURRENT_LINK" ]]; then
        fail "Refusing to remove a non-symlink at $CURRENT_LINK."
    else
        log "No current-install symlink was present."
    fi
    if [[ -f "$CONFIG_FILE" ]] && grep -Fq "FLASH_PHYSX_ENV_V1" "$CONFIG_FILE"; then
        rm -f -- "$CONFIG_FILE"
        rmdir "$CONFIG_DIR" 2>/dev/null || true
        log "Removed FLASH-managed PhysX environment file."
    fi
    log "SDK source and build directories were retained; no user projects or data were removed."
}

package_available() {
    local candidate
    candidate="$(apt-cache policy "$1" 2>/dev/null | awk '/Candidate:/ {print $2; exit}')"
    [[ -n "$candidate" && "$candidate" != "(none)" ]]
}

package_installed() {
    local status
    status="$(dpkg-query -W -f='${db:Status-Status}' "$1" 2>/dev/null)" || return 1
    [[ "$status" == "installed" ]]
}

apt_update_with_lock_retry() {
    local timeout="${1:-$APT_LOCK_TIMEOUT}"
    local retry_interval="${2:-$APT_UPDATE_RETRY_INTERVAL}"
    local output_file start elapsed status wait_seconds remaining lock_owner owner_pid last_report=-30

    [[ "$timeout" =~ ^[1-9][0-9]*$ ]] ||
        fail "APT update lock timeout must be a positive integer."
    [[ "$retry_interval" =~ ^[1-9][0-9]*$ ]] ||
        fail "APT update retry interval must be a positive integer."

    # Authenticate before capturing apt output so a sudo password prompt stays visible.
    sudo -v || fail "Unable to obtain sudo credentials for APT."
    output_file="$(mktemp)" || fail "Unable to create a temporary APT output file."
    start="$SECONDS"

    log "Waiting up to ${timeout}s for APT metadata lock contention; retry interval: ${retry_interval}s."
    while true; do
        if sudo apt-get -o "DPkg::Lock::Timeout=$APT_LOCK_TIMEOUT" update >"$output_file" 2>&1; then
            cat -- "$output_file"
            rm -f -- "$output_file"
            return 0
        else
            status=$?
        fi

        # DPkg::Lock::Timeout does not cover /var/lib/apt/lists/lock used by update.
        # Retry only this known contention failure; repository/network errors stay fatal.
        if ! grep -Eq 'Could not get lock /var/lib/apt/lists/lock|Unable to lock directory /var/lib/apt/lists/?([[:space:]]|$)' "$output_file"; then
            cat -- "$output_file" >&2
            rm -f -- "$output_file"
            return "$status"
        fi

        elapsed=$((SECONDS - start))
        lock_owner="$(grep -m1 -Eo 'held by process [0-9]+ \([^)]*\)' "$output_file" || true)"
        if (( elapsed >= timeout )); then
            if [[ -n "$lock_owner" ]]; then
                owner_pid="${lock_owner#held by process }"
                owner_pid="${owner_pid%% *}"
                if [[ "$owner_pid" =~ ^[0-9]+$ ]]; then
                    warn "APT lock owner process snapshot (PID $owner_pid):"
                    ps -p "$owner_pid" -o pid=,ppid=,stat=,etime=,pcpu=,pmem=,args= >&2 ||
                        warn "Could not read PID $owner_pid; it may have exited or changed."
                fi
            fi
            cat -- "$output_file" >&2
            rm -f -- "$output_file"
            fail "APT lists lock remained busy for ${timeout}s. Inspect the reported owner process; do not delete APT lock files or terminate it without confirming what it is doing."
        fi

        remaining=$((timeout - elapsed))
        wait_seconds="$retry_interval"
        (( wait_seconds > remaining )) && wait_seconds="$remaining"
        if (( elapsed - last_report >= 30 )); then
            warn "APT lists lock is busy${lock_owner:+ (${lock_owner})}; retrying in ${wait_seconds}s (${elapsed}/${timeout}s elapsed)."
            last_report="$elapsed"
        fi
        sleep "$wait_seconds"
    done
}
install_dependencies() {
    local required=(build-essential cmake git curl python3 ca-certificates pciutils)
    [[ "$(uname -m)" == "x86_64" ]] && required+=(clang)
    local missing=() package

    for package in "${required[@]}"; do
        package_installed "$package" || missing+=("$package")
    done

    if ((${#missing[@]} == 0)); then
        log "All required build dependencies are already installed; skipping APT metadata refresh."
        return 0
    fi

    log "Missing build dependencies: ${missing[*]}"
    log "Refreshing APT metadata; no system upgrade will be run..."
    apt_update_with_lock_retry ||
        fail "apt-get update failed. Check Kali repositories/network."

    for package in "${missing[@]}"; do
        package_available "$package" || fail "Required APT package '$package' is unavailable. Check Kali repositories."
    done

    log "Installing missing PhysX build dependencies..."
    log "APT will wait up to $APT_LOCK_TIMEOUT seconds for dpkg. Never delete dpkg lock files."
    if ! sudo env DEBIAN_FRONTEND=noninteractive apt-get \
        -o "DPkg::Lock::Timeout=$APT_LOCK_TIMEOUT" install -y --no-install-recommends "${missing[@]}"; then
        fail "APT dependency installation failed. Let any active package manager finish, then rerun."
    fi
}
calculate_jobs() {
    local cpus memory_gib
    cpus="$(getconf _NPROCESSORS_ONLN 2>/dev/null || printf '1')"
    [[ "$cpus" =~ ^[0-9]+$ ]] || cpus=1
    memory_gib="$(awk '/MemAvailable:/ {printf "%d", $2 / 1048576; exit}' /proc/meminfo 2>/dev/null || printf '1')"
    [[ "$memory_gib" =~ ^[0-9]+$ ]] || memory_gib=1
    (( memory_gib < 1 )) && memory_gib=1
    BUILD_JOBS=$((memory_gib / 2))
    (( BUILD_JOBS < 1 )) && BUILD_JOBS=1
    (( BUILD_JOBS > cpus )) && BUILD_JOBS="$cpus"
    (( BUILD_JOBS > 8 )) && BUILD_JOBS=8
    if [[ -n "${MAX_JOBS:-}" ]]; then
        [[ "$MAX_JOBS" =~ ^[1-9][0-9]*$ ]] || fail "MAX_JOBS must be a positive integer."
        BUILD_JOBS="$MAX_JOBS"
        (( BUILD_JOBS > cpus )) && warn "MAX_JOBS exceeds online CPU threads; limiting to $cpus."
        (( BUILD_JOBS > cpus )) && BUILD_JOBS="$cpus"
    fi
}

prepare_source() {
    local source_dir="$1"
    if [[ -d "$source_dir/.git" ]]; then
        local current
        current="$(git -C "$source_dir" rev-parse HEAD 2>/dev/null || true)"
        [[ "$current" == "$UPSTREAM_COMMIT" ]] ||
            fail "Existing source cache does not match the pinned PhysX release. Move it aside: $source_dir"
    else
        [[ ! -e "$source_dir" ]] || fail "Refusing to overwrite a non-Git directory: $source_dir"
        mkdir -p "$source_dir"
        log "Downloading NVIDIA PhysX source tag $UPSTREAM_TAG..."
        git -C "$source_dir" init --quiet
        git -C "$source_dir" remote add origin "$UPSTREAM_URL"
        git -C "$source_dir" fetch --quiet --depth 1 origin "refs/tags/$UPSTREAM_TAG" ||
            fail "Could not fetch NVIDIA PhysX tag $UPSTREAM_TAG."
        git -C "$source_dir" checkout --quiet --detach FETCH_HEAD ||
            fail "Could not check out the NVIDIA PhysX tag."
        current="$(git -C "$source_dir" rev-parse HEAD)"
        [[ "$current" == "$UPSTREAM_COMMIT" ]] ||
            fail "Upstream tag resolved to unexpected commit $current; expected $UPSTREAM_COMMIT."
    fi

    local version_header="$source_dir/physx/include/foundation/PxPhysicsVersion.h"
    [[ -r "$version_header" ]] || fail "PhysX version header was not found."
    local major minor patch version
    major="$(awk '$2=="PX_PHYSICS_VERSION_MAJOR" {print $3; exit}' "$version_header")"
    minor="$(awk '$2=="PX_PHYSICS_VERSION_MINOR" {print $3; exit}' "$version_header")"
    patch="$(awk '$2=="PX_PHYSICS_VERSION_BUGFIX" {print $3; exit}' "$version_header")"
    version="$major.$minor.$patch"
    [[ "$version" == "$EXPECTED_PHYSX_VERSION" ]] ||
        fail "Unexpected PhysX source version $version; expected $EXPECTED_PHYSX_VERSION."
    log "Verified PhysX SDK $version at commit $UPSTREAM_COMMIT."
}

make_custom_preset() {
    local physx_dir="$1" preset_name="$2" base_preset="$3" gpu="$4"
    local preset_dir="$physx_dir/buildtools/presets/public"
    local template="$preset_dir/$base_preset.xml"
    local output="$preset_dir/$preset_name.xml"
    [[ -r "$template" ]] || fail "Upstream preset is missing: $template"

    python3 - "$template" "$output" "$preset_name" "$gpu" <<'PY'
import sys
import xml.etree.ElementTree as ET

source, destination, preset_name, gpu = sys.argv[1:]
tree = ET.parse(source)
root = tree.getroot()
root.set("name", preset_name)
scalar_math_found = False

for switch in root.findall("./CMakeSwitches/cmakeSwitch"):
    name = switch.get("name")
    if name in {"PX_BUILDSNIPPETS", "PX_BUILDPVDRUNTIME"}:
        switch.set("value", "False")
    elif name == "PX_GENERATE_GPU_PROJECTS":
        switch.set("value", "True" if gpu == "1" else "False")
    elif name == "PX_GENERATE_GPU_PROJECTS_ONLY":
        switch.set("value", "False")
    elif name == "PX_GENERATE_STATIC_LIBRARIES":
        switch.set("value", "True")
    elif name == "PX_SCALAR_MATH":
        # False means do not disable SIMD math in the PhysX build.
        switch.set("value", "False")
        scalar_math_found = True

if not scalar_math_found:
    switches = root.find("./CMakeSwitches")
    ET.SubElement(
        switches,
        "cmakeSwitch",
        {
            "name": "PX_SCALAR_MATH",
            "value": "False",
            "comment": "Keep PhysX SIMD math enabled",
        },
    )

for parameter in root.findall("./CMakeParams/cmakeParam"):
    if parameter.get("name") == "CMAKE_INSTALL_PREFIX":
        parameter.set("value", f"install/{preset_name}/PhysX")

ET.indent(tree, space="  ")
tree.write(destination, encoding="utf-8", xml_declaration=True)
PY
    [[ -s "$output" ]] || fail "Could not generate local PhysX build preset."
    log "Prepared minimal $preset_name preset (snippets and OmniPVD disabled)."
}

write_environment() {
    local install_path="$1" gpu_enabled="$2" gpu_device="$3"
    local library_dirs
    library_dirs="$(find "$install_path" -type f \( -name '*.so' -o -name '*.so.*' -o -name '*.a' \) -printf '%h\n' 2>/dev/null | sort -u | paste -sd: -)"
    mkdir -p "$CONFIG_DIR"
    {
        printf '# FLASH_PHYSX_ENV_V1\n'
        printf '# Source this file in a shell to use the FLASH PhysX SDK.\n'
        printf 'export PHYSX_ROOT=%q\n' "$CURRENT_LINK"
        printf 'export PHYSX_INCLUDE_DIR=%q\n' "$CURRENT_LINK/include"
        printf 'export PHYSX_LIBRARY_DIRS=%q\n' "$library_dirs"
        printf 'export CMAKE_PREFIX_PATH="$PHYSX_ROOT${CMAKE_PREFIX_PATH:+:$CMAKE_PREFIX_PATH}"\n'
        if [[ -n "$library_dirs" ]]; then
            printf 'export LD_LIBRARY_PATH="$PHYSX_LIBRARY_DIRS${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"\n'
        fi
        if [[ "$gpu_enabled" == "1" ]]; then
            printf 'export PHYSX_GPU_DEVICE="${PHYSX_GPU_DEVICE:-%s}"\n' "$gpu_device"
        fi
    } > "$CONFIG_FILE"
    chmod 600 "$CONFIG_FILE"
}

install_sdk() {
    [[ "$EUID" -ne 0 ]] || fail "Run this installer as your normal user, not with sudo."
    command -v sudo >/dev/null 2>&1 || fail "sudo is required to install missing APT build dependencies."
    command -v apt-get >/dev/null 2>&1 || fail "apt-get was not found."
    command -v apt-cache >/dev/null 2>&1 || fail "apt-cache was not found."
    check_os

    local architecture glibc
    architecture="$(uname -m)"
    case "$architecture" in
        x86_64|aarch64) ;;
        *) fail "PhysX 5.13.0 Linux builds support x86_64 and aarch64; detected $architecture." ;;
    esac
    glibc="$(read_glibc_version)"
    [[ -n "$glibc" ]] || fail "Could not determine glibc version."
    version_ge "$glibc" "2.31" || fail "PhysX requires glibc 2.31 or newer; detected $glibc."

    log "CPU PhysX is compatible with NVIDIA, AMD and Intel systems, including iGPU-only systems."
    log "The upstream PhysX GPU backend is NVIDIA CUDA-only; AMD/Intel GPU compute is not provided."
    detect_all_gpus

    if [[ "$GPU_MODE" == "on" ]]; then
        detect_gpu_support || fail "NVIDIA CUDA PhysX was requested but cannot be enabled: $GPU_REASON"
    elif [[ "$GPU_MODE" == "auto" ]]; then
        if detect_gpu_support; then
            log "GPU PhysX will be built: $GPU_REASON"
        else
            log "Using CPU-only PhysX: $GPU_REASON"
        fi
    else
        GPU_READY=0
        log "GPU PhysX disabled by request; CPU-only build selected."
    fi

    sudo -v
    install_dependencies

    command -v cmake >/dev/null 2>&1 || fail "CMake was not installed."
    local cmake_version
    cmake_version="$(cmake --version | awk 'NR==1 {print $3}')"
    version_ge "$cmake_version" "3.21" || fail "PhysX 5.13.0 requires CMake 3.21 or newer; detected $cmake_version."

    local base_preset preset_name compiler
    # The .flash suffix preserves the upstream platform name: generate_projects.sh
    # strips the suffix before asking Packman to resolve Linux dependencies.
    if (( GPU_READY == 1 )); then
        base_preset="linux-clang"
        preset_name="linux-clang.flash"
        compiler="clang"
    elif [[ "$architecture" == "aarch64" ]]; then
        base_preset="linux-gcc-cpu-only"
        preset_name="linux-gcc-cpu-only.flash"
        compiler="gcc"
    else
        base_preset="linux-clang-cpu-only"
        preset_name="linux-clang-cpu-only.flash"
        compiler="clang"
    fi
    command -v "$compiler" >/dev/null 2>&1 || fail "Required compiler '$compiler' was not found after dependency installation."

    local source_dir="$CACHE_ROOT/source-$UPSTREAM_TAG"
    local physx_dir="$source_dir/physx"
    local install_path="$physx_dir/install/$preset_name/PhysX"
    mkdir -p "$CACHE_ROOT" "$LINK_ROOT"
    [[ ! -e "$CURRENT_LINK" || -L "$CURRENT_LINK" ]] ||
        fail "Refusing to replace non-symlink installation path: $CURRENT_LINK"

    prepare_source "$source_dir"
    make_custom_preset "$physx_dir" "$preset_name" "$base_preset" "$GPU_READY"

    calculate_jobs
    if (( GPU_READY == 1 )); then export CUDACXX="$CUDA_COMPILER"; fi
    log "Generating the PhysX $preset_name build..."
    (
        cd "$physx_dir"
        ./generate_projects.sh "$preset_name"
    ) || fail "PhysX project generation failed. Review the Packman/CMake output above."

    local build_dir="$physx_dir/compiler/$preset_name-release"
    [[ -d "$build_dir" ]] || fail "Expected PhysX build directory was not generated: $build_dir"
    log "Building PhysX with $BUILD_JOBS parallel job(s)..."
    make -C "$build_dir" -j "$BUILD_JOBS" ||
        fail "PhysX compilation failed. The downloaded source and build tree were retained."
    log "Installing the SDK into its isolated user-local prefix..."
    make -C "$build_dir" install ||
        fail "PhysX make install failed."

    [[ -d "$install_path" ]] || fail "PhysX installation directory was not created: $install_path"
    local header_file foundation_lib gpu_lib=""
    header_file="$(find "$install_path" -type f -name 'PxPhysicsAPI.h' -print -quit)"
    [[ -n "$header_file" ]] || fail "Installed PhysX headers were not found."
    foundation_lib="$(find "$install_path" -type f -name '*PhysXFoundation*' -print -quit)"
    [[ -n "$foundation_lib" ]] || fail "Installed PhysX Foundation library was not found."

    if (( GPU_READY == 1 )); then
        gpu_lib="$(find "$install_path" -type f -name '*PhysXGpu*.so*' -print -quit)"
        if [[ -z "$gpu_lib" ]]; then
            gpu_lib="$(find "$physx_dir/bin" -type f -name '*PhysXGpu*.so*' -print -quit 2>/dev/null || true)"
            if [[ -n "$gpu_lib" ]]; then
                mkdir -p "$install_path/lib"
                cp -f -- "$gpu_lib" "$install_path/lib/"
                gpu_lib="$install_path/lib/$(basename -- "$gpu_lib")"
            fi
        fi
        [[ -n "$gpu_lib" ]] || fail "GPU build completed without an installable PhysXGpu shared library. CPU output was retained; GPU support is not being reported as installed."
    fi

    cat > "$install_path/FLASH-PHYSX-METADATA.txt" <<META
FLASH NVIDIA PhysX SDK
SDK version: $EXPECTED_PHYSX_VERSION
Upstream tag: $UPSTREAM_TAG
Upstream commit: $UPSTREAM_COMMIT
Build preset: $preset_name
Build configuration: release
GPU PhysX (NVIDIA CUDA): $([[ "$GPU_READY" == "1" ]] && printf 'enabled' || printf 'disabled')
Graphics vendor policy: NVIDIA/AMD/Intel CPU-backend compatible
GPU device ordinal: $GPU_DEVICE
META

    local temporary_link="$LINK_ROOT/.current.$$"
    rm -f -- "$temporary_link"
    ln -s -- "$install_path" "$temporary_link"
    mv -Tf -- "$temporary_link" "$CURRENT_LINK"

    if (( GPU_READY == 1 )); then
        write_environment "$install_path" "1" "$GPU_DEVICE"
    else
        write_environment "$install_path" "0" "-1"
    fi

    printf '\n'
    log "PhysX SDK $EXPECTED_PHYSX_VERSION installed and verified."
    printf 'SDK root: %s\n' "$CURRENT_LINK"
    printf 'Headers:  %s\n' "$CURRENT_LINK/include"
    printf 'Config:   %s\n' "$CONFIG_FILE"
    if (( GPU_READY == 1 )); then
        printf 'GPU backend: NVIDIA CUDA enabled (device ordinal %s)\n' "$GPU_DEVICE"
        printf 'GPU lib:  %s\n' "$gpu_lib"
    else
        printf 'GPU backend: not built; CPU PhysX is available on NVIDIA, AMD and Intel systems.\n'
        printf 'Reason:      %s\n' "$GPU_REASON"
    fi
    printf '\nTo configure the current shell:\n  source %q\n' "$CONFIG_FILE"
    printf 'To inspect the installation:\n  %q --status\n' "$0"
    log "No NVIDIA driver, kernel module, clock, voltage, bootloader or desktop setting was modified."
    log "No automatic reboot will be performed."
}

main() {
    while (($#)); do
        case "$1" in
            --gpu)
                (($# >= 2)) || fail "--gpu requires auto, on, or off."
                GPU_MODE="$2"
                shift 2
                ;;
            --cpu-only)
                GPU_MODE="off"
                shift
                ;;
            --diagnose)
                ACTION="diagnose"
                shift
                ;;
            --status)
                ACTION="status"
                shift
                ;;
            --uninstall)
                ACTION="uninstall"
                shift
                ;;
            --help|-h)
                usage
                return 0
                ;;
            *)
                fail "Unsupported argument: $1"
                ;;
        esac
    done

    case "$GPU_MODE" in auto|on|off) ;; *) fail "Invalid GPU mode '$GPU_MODE'; expected auto, on, or off." ;; esac

    case "$ACTION" in
        diagnose)
            diagnose
            ;;
        status)
            [[ "$EUID" -ne 0 ]] || fail "Run --status as the normal user, not with sudo."
            show_status
            ;;
        uninstall)
            uninstall_flash_links
            ;;
        install)
            install_sdk
            ;;
    esac
}

main "$@"
