#!/usr/bin/env bash

set -Eeuo pipefail

usage() {
    cat <<'EOF'
Usage:
  capture.sh preflight
  capture.sh session --description DESCRIPTION --artifacts-root PATH \
    --result-file PATH

Protocol:
  READINESS confirmed
  START enable_dp12
  CONFIRM enable_dp12
  STOP enable_dp12
  START thumbnail_hover
  CONFIRM thumbnail_hover
  STOP thumbnail_hover
  OBSERVED_FLICKER yes|no
  FINALIZE

ABORT ends an incomplete session through the normal cleanup path.
EOF
}

require_commands() {
    local missing=0
    local command_name
    for command_name in awk journalctl udevadm lspci lsmod sha256sum tar; do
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
    mkdir -p "$state_dir" "${run_dir}/enable_dp12" "${run_dir}/thumbnail_hover"
}

write_initial_readme() {
    cat >"${run_dir}/README.md" <<EOF
# Ubuntu desktop DisplayPort MST trigger test

## Run identity

- Run ID: \`${run_id}\`
- Description: \`${description}\`
- Started: $(date '+%Y-%m-%d %H:%M:%S %z')
- Host: \`$(hostname)\`
- Status: capturing

## Scope

This run records two manually controlled phases on the Ubuntu desktop with the
RTX 3060 connected to a Dell U2414H DisplayPort daisy chain. The first phase
enables DP 1.2 on the first U2414H. The second attempts the reported Netflix
thumbnail-hover trigger after the MST topology is active.

## Initial state

- Physical DisplayPort daisy chain connected
- DP 1.2 disabled on the first U2414H
- Netflix thumbnail page loaded in the Ubuntu browser
- Hover previews manually confirmed before capture

## Files

- \`readiness.txt\`: operator confirmation of the initial state
- \`environment.txt\`: GPU, driver, DRM, connector, mode, and EDID context
- \`enable_dp12/\`: DP 1.2 enable logs, timing, and connector snapshots
- \`thumbnail_hover/\`: trigger-attempt logs, timing, snapshots, and result
- \`kernel-boot.log\`: boot-wide kernel journal saved at finalization
EOF
}

collect_connector_state() {
    local connector_dir connector mode
    for connector_dir in /sys/class/drm/card*-*; do
        [[ -f "${connector_dir}/status" ]] || continue
        connector="${connector_dir##*/}"
        printf 'connector=%s\n' "$connector"
        printf 'status=%s\n' "$(<"${connector_dir}/status")"
        if [[ -f "${connector_dir}/enabled" ]]; then
            printf 'enabled=%s\n' "$(<"${connector_dir}/enabled")"
        fi
        if [[ -f "${connector_dir}/modes" ]]; then
            printf 'modes_begin\n'
            while IFS= read -r mode; do
                printf '  %s\n' "$mode"
            done <"${connector_dir}/modes"
            printf 'modes_end\n'
        fi
        if [[ -s "${connector_dir}/edid" ]]; then
            printf 'edid_sha256=%s\n' \
                "$(sha256sum "${connector_dir}/edid" | awk '{print $1}')"
        else
            printf 'edid_sha256=unavailable\n'
        fi
        printf '\n'
    done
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
        printf '\n## Nvidia module metadata\n'
        modinfo nvidia 2>&1 | grep -E '^(filename|version|license):' || true
        printf '\n## Nvidia proc driver version\n'
        cat /proc/driver/nvidia/version 2>&1 || true
        printf '\n## nvidia-smi GPU and driver\n'
        nvidia-smi --query-gpu=name,driver_version --format=csv,noheader 2>&1 || true
        printf '\n## Initial DRM connector state\n'
        collect_connector_state
    } >"${run_dir}/environment.txt"
}

enable_drm_debug() {
    printf '0x1ff\n' | sudo -n tee /sys/module/drm/parameters/debug >/dev/null
}

start_capture() {
    local phase="$1"
    active_phase="$phase"
    active_confirmed=0
    phase_dir="${run_dir}/${phase}"
    printf 'capture_started=%s\n' "$(date '+%Y-%m-%d %H:%M:%S.%N %z')" \
        >"${phase_dir}/timing.txt"
    sudo -n journalctl -kf -n 0 -o short-monotonic \
        >"${phase_dir}/kernel-live.log" &
    journal_pid=$!
    sudo -n udevadm monitor --kernel --property --subsystem-match=drm \
        >"${phase_dir}/drm-udev.log" &
    udev_pid=$!
    sleep 1
    collect_connector_state >"${phase_dir}/connectors-start.txt"
}

confirm_phase() {
    local phase="$1"
    [[ "$active_phase" == "$phase" ]] || return 2
    ((active_confirmed == 0)) || return 2
    printf 'operator_confirmed=%s\n' "$(date '+%Y-%m-%d %H:%M:%S.%N %z')" \
        >>"${run_dir}/${phase}/timing.txt"
    active_confirmed=1
}

stop_capture() {
    if [[ -n "${active_phase:-}" ]]; then
        collect_connector_state >"${run_dir}/${active_phase}/connectors-stop.txt"
    fi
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
    active_confirmed=0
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
- Flickering observed: \`$(<"${run_dir}/thumbnail_hover/observation.txt")\`
EOF
    rm -rf -- "$state_dir"
    sync
}

validate_run() {
    local required
    for required in README.md readiness.txt environment.txt kernel-boot.log \
        enable_dp12/kernel-live.log enable_dp12/drm-udev.log \
        enable_dp12/timing.txt enable_dp12/connectors-start.txt \
        enable_dp12/connectors-stop.txt thumbnail_hover/kernel-live.log \
        thumbnail_hover/drm-udev.log thumbnail_hover/timing.txt \
        thumbnail_hover/connectors-start.txt thumbnail_hover/connectors-stop.txt \
        thumbnail_hover/observation.txt; do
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
    (cd "$artifacts_root" && sha256sum "$archive_name" >"${archive_name}.sha256")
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
        sed -i -e 's/- Status: capturing/- Status: incomplete/' \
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
    readiness_done=0
    enable_dp12_done=0
    thumbnail_hover_done=0
    flicker_recorded=0
    active_phase=""
    active_confirmed=0
    journal_pid=""
    udev_pid=""
    trap cleanup_on_error EXIT INT TERM
    enable_drm_debug
    printf 'READY %s\n' "$run_id"

    local command argument extra
    while IFS=' ' read -r command argument extra; do
        command="${command%$'\r'}"
        argument="${argument%$'\r'}"
        extra="${extra%$'\r'}"
        [[ -z "${extra:-}" ]] || protocol_error "too many fields"
        case "$command" in
            READINESS)
                [[ "$argument" == confirmed ]] || protocol_error "invalid readiness"
                ((readiness_done == 0)) || protocol_error "readiness already recorded"
                printf 'confirmed=%s\n' "$(date '+%Y-%m-%d %H:%M:%S.%N %z')" \
                    >"${run_dir}/readiness.txt"
                readiness_done=1
                printf 'OK READINESS confirmed\n'
                ;;
            START)
                ((readiness_done == 1)) || protocol_error "readiness required"
                [[ -z "$active_phase" ]] || protocol_error "phase already active"
                case "$argument" in
                    enable_dp12)
                        ((enable_dp12_done == 0 && thumbnail_hover_done == 0)) \
                            || protocol_error "enable_dp12 out of order"
                        ;;
                    thumbnail_hover)
                        ((enable_dp12_done == 1 && thumbnail_hover_done == 0)) \
                            || protocol_error "thumbnail_hover out of order"
                        ;;
                    *) protocol_error "unknown phase: $argument" ;;
                esac
                start_capture "$argument"
                printf 'OK START %s\n' "$argument"
                ;;
            CONFIRM)
                [[ "$argument" == "$active_phase" ]] \
                    || protocol_error "wrong phase confirmation"
                confirm_phase "$argument" || protocol_error "invalid confirmation"
                printf 'OK CONFIRM %s\n' "$argument"
                ;;
            STOP)
                [[ "$argument" == "$active_phase" ]] || protocol_error "wrong phase stop"
                ((active_confirmed == 1)) || protocol_error "phase not confirmed"
                stop_capture
                if [[ "$argument" == enable_dp12 ]]; then
                    enable_dp12_done=1
                else
                    thumbnail_hover_done=1
                fi
                printf 'OK STOP %s\n' "$argument"
                ;;
            OBSERVED_FLICKER)
                ((enable_dp12_done == 1 && thumbnail_hover_done == 1)) \
                    || protocol_error "phases incomplete"
                ((flicker_recorded == 0)) || protocol_error "observation already recorded"
                [[ "$argument" == yes || "$argument" == no ]] \
                    || protocol_error "observation must be yes or no"
                printf '%s\n' "$argument" \
                    >"${run_dir}/thumbnail_hover/observation.txt"
                flicker_recorded=1
                printf 'OK OBSERVED_FLICKER %s\n' "$argument"
                ;;
            FINALIZE)
                [[ -z "${argument:-}" ]] || protocol_error "FINALIZE takes no arguments"
                [[ -z "$active_phase" ]] || protocol_error "phase still active"
                ((readiness_done == 1 && enable_dp12_done == 1)) \
                    || protocol_error "setup incomplete"
                ((thumbnail_hover_done == 1 && flicker_recorded == 1)) \
                    || protocol_error "trigger result incomplete"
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
                [[ -z "${argument:-}" ]] || protocol_error "ABORT takes no arguments"
                return 130
                ;;
            *) protocol_error "unknown command: $command" ;;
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
                --description) description="${2:-}"; shift 2 ;;
                --artifacts-root) artifacts_root="${2:-}"; shift 2 ;;
                --result-file) result_file="${2:-}"; shift 2 ;;
                *) echo "Unknown argument: $1" >&2; usage >&2; exit 2 ;;
            esac
        done
        valid_description "$description" || { echo "Invalid --description" >&2; exit 2; }
        [[ "$artifacts_root" = /* ]] || { echo "Invalid --artifacts-root" >&2; exit 2; }
        [[ "$result_file" = /* ]] || { echo "Invalid --result-file" >&2; exit 2; }
        mkdir -p "$artifacts_root"
        rm -f -- "$result_file"
        run_session
        ;;
    -h|--help|"") usage ;;
    *) echo "Unknown command: $command_name" >&2; usage >&2; exit 2 ;;
esac
