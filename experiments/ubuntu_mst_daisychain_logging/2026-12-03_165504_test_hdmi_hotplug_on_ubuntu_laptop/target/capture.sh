#!/usr/bin/env bash

set -Eeuo pipefail

usage() {
    cat <<'EOF'
Usage:
  capture.sh preflight
  capture.sh session --description DESCRIPTION --artifacts-root PATH \
    --result-file PATH

The session command accepts a line-oriented control protocol on standard input:

  START disconnect
  STOP disconnect
  START reconnect
  STOP reconnect
  FINALIZE

ABORT ends an incomplete session through the normal cleanup path.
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
        echo "Noninteractive sudo is required for the capture" >&2
        return 1
    }
    sudo -n test -r /sys/module/drm/parameters/debug || {
        echo "Cannot read /sys/module/drm/parameters/debug with sudo" >&2
        return 1
    }
    sudo -n test -w /sys/module/drm/parameters/debug || {
        echo "Cannot write /sys/module/drm/parameters/debug with sudo" >&2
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
    mkdir -p "$state_dir" "${run_dir}/disconnect" "${run_dir}/reconnect"
}

write_initial_readme() {
    cat >"${run_dir}/README.md" <<EOF
# Ubuntu laptop HDMI hotplug test

## Run identity

- Run ID: \`${run_id}\`
- Description: \`${description}\`
- Started: $(date '+%Y-%m-%d %H:%M:%S %z')
- Host: \`$(hostname)\`
- Status: capturing

## Scope

This run records one manual HDMI disconnect/reconnect cycle between an Ubuntu
laptop and a Dell U2414H. It exercises Linux DRM connector, hotplug, EDID, and
modeset logging without DisplayPort or MST. It is not evidence about the Dell
U2414H MST flicker.

## Operator observations

- Initial state: HDMI connected
- Disconnect phase: controlled by the local controller
- Reconnect phase: controlled by the local controller
- Unexpected behavior: TODO

## Files

- \`environment.txt\`: system, GPU, driver, and DRM-debug context
- \`disconnect/\`: logs and remote timing for the HDMI disconnect
- \`reconnect/\`: fresh logs and remote timing for the HDMI reconnect
- \`kernel-boot.log\`: boot-wide kernel journal saved at finalization
EOF
}

collect_environment() {
    original_drm_debug="$(sudo -n cat /sys/module/drm/parameters/debug)"
    printf '%s\n' "$original_drm_debug" >"${state_dir}/original_drm_debug"

    {
        printf 'capture_initialized=%s\n' "$(date '+%Y-%m-%d %H:%M:%S %z')"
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
    local phase="$1"
    active_phase="$phase"
    phase_dir="${run_dir}/${phase}"
    printf 'capture_started=%s\n' "$(date '+%Y-%m-%d %H:%M:%S.%N %z')" \
        >"${phase_dir}/timing.txt"

    sudo -n journalctl -kf -o short-monotonic >"${phase_dir}/kernel-live.log" &
    journal_pid=$!
    sudo -n udevadm monitor --kernel --property --subsystem-match=drm \
        >"${phase_dir}/drm-udev.log" &
    udev_pid=$!
    sleep 1
}

stop_capture() {
    if [[ -n "${journal_pid:-}" || -n "${udev_pid:-}" ]]; then
        sudo -n kill "${journal_pid:-}" "${udev_pid:-}" 2>/dev/null || true
        [[ -z "${journal_pid:-}" ]] || wait "$journal_pid" 2>/dev/null || true
        [[ -z "${udev_pid:-}" ]] || wait "$udev_pid" 2>/dev/null || true
    fi
    if [[ -n "${active_phase:-}" ]]; then
        printf 'capture_stopped=%s\n' "$(date '+%Y-%m-%d %H:%M:%S.%N %z')" \
            >>"${run_dir}/${active_phase}/timing.txt"
    fi
    journal_pid=""
    udev_pid=""
    active_phase=""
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
- Previous \`drm.debug\` value restored: \`$(<"${state_dir}/original_drm_debug")\`
EOF
    rm -rf -- "$state_dir"
    sync
}

validate_run() {
    local required
    for required in \
        README.md \
        environment.txt \
        kernel-boot.log \
        disconnect/kernel-live.log \
        disconnect/drm-udev.log \
        disconnect/timing.txt \
        reconnect/kernel-live.log \
        reconnect/drm-udev.log \
        reconnect/timing.txt; do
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
}

write_result() {
    {
        printf 'RUN_ID=%s\n' "$run_id"
        printf 'ARCHIVE=%s\n' "$archive_path"
        printf 'CHECKSUM=%s\n' "$checksum_path"
    } >"$result_file"
}

cleanup_on_error() {
    local exit_code="$?"
    trap - EXIT INT TERM
    stop_capture || true
    restore_drm_debug || true
    rm -f -- "${result_file:-}" || true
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

protocol_error() {
    echo "Protocol error: $1" >&2
    return 2
}

run_session() {
    preflight
    create_run
    write_initial_readme
    collect_environment

    disconnect_done=0
    reconnect_done=0
    active_phase=""
    journal_pid=""
    udev_pid=""

    trap cleanup_on_error EXIT INT TERM
    enable_drm_debug
    printf 'READY %s\n' "$run_id"

    local command phase extra
    while IFS=' ' read -r command phase extra; do
        command="${command%$'\r'}"
        phase="${phase%$'\r'}"
        extra="${extra%$'\r'}"
        [[ -z "${extra:-}" ]] || protocol_error "too many fields"
        case "$command" in
            START)
                [[ -z "$active_phase" ]] || protocol_error "a phase is already active"
                case "$phase" in
                    disconnect)
                        ((disconnect_done == 0 && reconnect_done == 0)) \
                            || protocol_error "disconnect phase is out of order"
                        ;;
                    reconnect)
                        ((disconnect_done == 1 && reconnect_done == 0)) \
                            || protocol_error "reconnect phase is out of order"
                        ;;
                    *)
                        protocol_error "unknown phase: $phase"
                        ;;
                esac
                start_capture "$phase"
                printf 'OK START %s\n' "$phase"
                ;;
            STOP)
                [[ -n "$active_phase" ]] || protocol_error "no phase is active"
                [[ "$phase" == "$active_phase" ]] \
                    || protocol_error "attempted to stop the wrong phase"
                stop_capture
                if [[ "$phase" == disconnect ]]; then
                    disconnect_done=1
                else
                    reconnect_done=1
                fi
                printf 'OK STOP %s\n' "$phase"
                ;;
            FINALIZE)
                [[ -z "${phase:-}" ]] || protocol_error "FINALIZE takes no arguments"
                [[ -z "$active_phase" ]] || protocol_error "a phase is still active"
                ((disconnect_done == 1 && reconnect_done == 1)) \
                    || protocol_error "both phases must complete before finalization"
                restore_drm_debug
                finalize_run
                validate_run
                package_run
                write_result
                trap - EXIT INT TERM
                printf 'OK FINALIZE\n'
                return 0
                ;;
            ABORT)
                [[ -z "${phase:-}" ]] || protocol_error "ABORT takes no arguments"
                return 130
                ;;
            *)
                protocol_error "unknown command: $command"
                ;;
        esac
    done

    echo "Control channel closed before FINALIZE" >&2
    return 1
}

command_name="${1:-}"
shift || true

case "$command_name" in
    preflight)
        (($# == 0)) || { usage >&2; exit 2; }
        preflight
        ;;
    session)
        description=""
        artifacts_root=""
        result_file=""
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
                --result-file)
                    result_file="${2:-}"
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
        [[ "$result_file" = /* ]] || {
            echo "--result-file must be an absolute path" >&2
            exit 2
        }
        mkdir -p "$artifacts_root"
        rm -f -- "$result_file"
        run_session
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
