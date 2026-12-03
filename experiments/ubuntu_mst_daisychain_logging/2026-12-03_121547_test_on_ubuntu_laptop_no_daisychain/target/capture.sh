#!/usr/bin/env bash

set -Eeuo pipefail

usage() {
    cat <<'EOF'
Usage:
  capture.sh preflight
  capture.sh run --description DESCRIPTION --artifacts-root PATH --duration SECONDS

The run command performs a timed no-daisy-chain capture, packages the files
beside the run directory, and writes a SHA-256 sidecar for the tarball.
EOF
}

require_commands() {
    local missing=0
    local command_name
    for command_name in journalctl udevadm lspci lsmod sha256sum tar; do
        if ! command -v "$command_name" >/dev/null; then
            echo "Missing required command: $command_name" >&2
            missing=1
        fi
    done
    ((missing == 0))
}

preflight() {
    require_commands
    sudo -n true || {
        echo "Noninteractive sudo is required for the automated capture" >&2
        return 1
    }
    sudo -n test -r /sys/module/drm/parameters/debug || {
        echo "Cannot read /sys/module/drm/parameters/debug with sudo" >&2
        return 1
    }
}

valid_description() {
    [[ "$1" =~ ^[a-z0-9]+(_[a-z0-9]+)*$ ]]
}

create_run() {
    run_timestamp="$(date '+%Y-%m-%d_%H%M%S')"
    run_id="${run_timestamp}_${description}"
    run_dir="${artifacts_root}/${run_id}"
    state_dir="${run_dir}/.capture_state"

    [[ ! -e "$run_dir" ]] || {
        echo "Run directory already exists: $run_dir" >&2
        return 1
    }
    mkdir -p "$state_dir"
}

write_initial_readme() {
    cat >"${run_dir}/README.md" <<EOF
# Ubuntu laptop capture workflow test

## Run identity

- Run ID: \`${run_id}\`
- Description: \`${description}\`
- Started: $(date '+%Y-%m-%d %H:%M:%S %z')
- Host: \`$(hostname)\`
- Status: capturing

## Scope

This run tests the logging workflow on an Ubuntu laptop without a DisplayPort
MST daisy chain. It is not evidence about the Dell U2414H flicker.

## Operator observations

- Actual display topology: TODO
- Actions performed during capture: TODO
- Unexpected behavior: TODO

## Files

- \`environment.txt\`: system, GPU, driver, and DRM-debug context
- \`kernel-live.log\`: live kernel journal during the timed capture
- \`drm-udev.log\`: DRM kernel uevents during the timed capture
- \`kernel-boot.log\`: boot-wide kernel journal saved at finalization
EOF
}

collect_environment() {
    original_drm_debug="$(sudo -n cat /sys/module/drm/parameters/debug)"
    printf '%s\n' "$original_drm_debug" >"${state_dir}/original_drm_debug"

    {
        printf 'capture_started=%s\n' "$(date '+%Y-%m-%d %H:%M:%S %z')"
        printf 'run_id=%s\n' "$run_id"
        printf 'hostname=%s\n' "$(hostname)"
        printf 'original_drm_debug=%s\n' "$original_drm_debug"
        printf '\n## uname -a\n'
        uname -a
        printf '\n## lspci display devices and drivers\n'
        lspci -nnk | grep -A3 -E 'VGA|3D|Display' || true
        printf '\n## loaded Nvidia or Nouveau modules\n'
        lsmod | grep -E 'nvidia|nouveau' || true
        printf '\n## Nvidia module license\n'
        modinfo nvidia 2>&1 | grep '^license' || true
        printf '\n## nvidia-smi\n'
        nvidia-smi 2>&1 || true
    } >"${run_dir}/environment.txt"
}

enable_drm_debug() {
    printf '0x1ff\n' | sudo -n tee /sys/module/drm/parameters/debug >/dev/null
}

start_capture() {
    sudo -n journalctl -kf -o short-monotonic >"${run_dir}/kernel-live.log" &
    journal_pid=$!
    printf '%s\n' "$journal_pid" >"${state_dir}/journal.pid"

    sudo -n udevadm monitor --kernel --property --subsystem-match=drm \
        >"${run_dir}/drm-udev.log" &
    udev_pid=$!
    printf '%s\n' "$udev_pid" >"${state_dir}/udev.pid"
}

stop_capture() {
    if [[ -n "${journal_pid:-}" || -n "${udev_pid:-}" ]]; then
        sudo -n kill "${journal_pid:-}" "${udev_pid:-}" 2>/dev/null || true
        [[ -z "${journal_pid:-}" ]] || wait "$journal_pid" 2>/dev/null || true
        [[ -z "${udev_pid:-}" ]] || wait "$udev_pid" 2>/dev/null || true
    fi
    journal_pid=""
    udev_pid=""
}

restore_drm_debug() {
    if [[ -f "${state_dir}/original_drm_debug" ]]; then
        original_drm_debug="$(<"${state_dir}/original_drm_debug")"
        printf '%s\n' "$original_drm_debug" \
            | sudo -n tee /sys/module/drm/parameters/debug >/dev/null
    fi
}

finalize_run() {
    sudo -n journalctl -k -b -o short-monotonic >"${run_dir}/kernel-boot.log"
    sed -i 's/- Status: capturing/- Status: complete/' "${run_dir}/README.md"
    cat >>"${run_dir}/README.md" <<EOF

## Completion

- Ended: $(date '+%Y-%m-%d %H:%M:%S %z')
- Requested duration: ${duration} seconds
- Previous \`drm.debug\` value restored: \`$(<"${state_dir}/original_drm_debug")\`
EOF
    rm -rf -- "$state_dir"
    sync
}

validate_run() {
    local required
    for required in README.md environment.txt kernel-live.log drm-udev.log kernel-boot.log; do
        [[ -f "${run_dir}/${required}" ]] || {
            echo "Missing capture output: ${run_dir}/${required}" >&2
            return 1
        }
    done
    grep -q -- '- Status: complete' "${run_dir}/README.md"
}

package_run() {
    archive_name="${run_id}.tar.gz"
    archive_path="${artifacts_root}/${archive_name}"
    checksum_path="${archive_path}.sha256"

    tar -czf "$archive_path" -C "$run_dir" .
    (
        cd "$artifacts_root"
        sha256sum "$archive_name" >"${archive_name}.sha256"
    )
    echo "ARCHIVE=${archive_path}"
    echo "CHECKSUM=${checksum_path}"
}

cleanup_on_error() {
    local exit_code="$?"
    trap - EXIT INT TERM
    stop_capture || true
    restore_drm_debug || true
    if [[ -n "${run_dir:-}" && -f "${run_dir}/README.md" ]]; then
        sed -i \
            -e 's/- Status: capturing/- Status: incomplete/' \
            -e 's/- Status: complete/- Status: incomplete/' \
            "${run_dir}/README.md" || true
        printf '\n## Failure\n\n- Script exit code: %s\n' "$exit_code" \
            >>"${run_dir}/README.md" || true
    fi
    exit "$exit_code"
}

run_capture() {
    preflight
    create_run
    write_initial_readme
    collect_environment

    trap cleanup_on_error EXIT INT TERM
    enable_drm_debug
    start_capture
    sleep "$duration"
    stop_capture
    restore_drm_debug
    finalize_run
    validate_run
    package_run
    trap - EXIT INT TERM
    echo "RUN_ID=${run_id}"
}

command_name="${1:-}"
shift || true

case "$command_name" in
    preflight)
        (($# == 0)) || { usage >&2; exit 2; }
        preflight
        ;;
    run)
        description=""
        artifacts_root=""
        duration=""
        while (($#)); do
            case "$1" in
                --description)
                    description="${2:-}"
                    shift 2
                    ;;
                --artifacts-root)
                    artifacts_root="${2:-}"
                    shift 2
                    ;;
                --duration)
                    duration="${2:-}"
                    shift 2
                    ;;
                *)
                    echo "Unknown argument: $1" >&2
                    usage >&2
                    exit 2
                    ;;
            esac
        done

        valid_description "$description" || {
            echo "Invalid or missing --description" >&2
            exit 2
        }
        [[ "$artifacts_root" = /* ]] || {
            echo "--artifacts-root must be an absolute path" >&2
            exit 2
        }
        [[ "$duration" =~ ^[1-9][0-9]*$ ]] || {
            echo "--duration must be a positive integer" >&2
            exit 2
        }
        mkdir -p "$artifacts_root"
        run_capture
        ;;
    -h|--help|"")
        usage
        ;;
    *)
        echo "Unknown command: $command_name" >&2
        usage >&2
        exit 2
        ;;
esac
