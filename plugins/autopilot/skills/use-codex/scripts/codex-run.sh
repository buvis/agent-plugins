#!/bin/bash
# Run a Codex agent non-interactively. Prefers the native `codex` CLI;
# falls back to `copilot`. Every call is non-interactive: a fresh one-shot
# run by default, or a resumed codex session via --resume-thread (codex
# backend only). This helper feeds automated dispatch.

set -eo pipefail

# Recursion guard. Refuse to dispatch a CLI agent from inside a CLI agent.
# ponytail: depth backstop is the real guard; the marker check is a nicety.
# Exported by this script, never from settings.json - a nested CLI never sees
# that env block. Markers are documented in ../references/host-markers.md.
if [ -n "${AUTOPILOT_DISPATCH_DEPTH:-}" ] && [ "$AUTOPILOT_DISPATCH_DEPTH" -ge 1 ]; then
    echo "refusing nested dispatch (depth=$AUTOPILOT_DISPATCH_DEPTH)" >&2
    exit 3
fi
if [ -n "${CODEX_SESSION_ID:-}" ] || [ -n "${COPILOT_CLI:-}" ]; then
    echo "refusing nested dispatch (already inside a CLI agent)" >&2
    exit 3
fi
export AUTOPILOT_DISPATCH_DEPTH=$(( ${AUTOPILOT_DISPATCH_DEPTH:-0} + 1 ))

# Ensure mise-managed tools (like copilot) are on PATH
if [ -z "${AUTOPILOT_NO_MISE:-}" ] && command -v mise &>/dev/null; then
    PATH="$(mise env -s bash < /dev/null 2>/dev/null | sed -n "s/^export PATH='\\(.*\\)'/\\1/p"):$PATH"
fi

# Backend selection: the native codex CLI is preferred (OpenAI ChatGPT
# subscription, no per-request billing multiplier). copilot is the fallback
# when codex is not installed.
if command -v codex &>/dev/null; then
    BACKEND="codex"
elif command -v copilot &>/dev/null; then
    BACKEND="copilot"
else
    # Exit 3 marks the route unavailable, so the caller takes the native fallback
    # instead of spending a retry on a runner that cannot start.
    echo "ERROR: neither 'codex' nor 'copilot' CLI found on PATH" >&2
    exit 3
fi

# Curated 1x-multiplier default for the copilot backend only. Picking the
# "highest-versioned" model silently lands on premium tiers (gpt-5.5 burned
# 25% of monthly Copilot quota in one run). Multipliers are not exposed via
# the CLI, so we hardcode Copilot's own recommended default and require
# -m/--model to opt into a higher-multiplier tier. The codex backend has no
# multiplier, so it uses codex's own configured default unless -m is given.
DEFAULT_COPILOT_MODEL="gpt-5.4"
MODEL=""
MODEL_SET=""
ALLOW_TOOLS=""
ALLOW_ALL=""
SILENT=""
ADD_DIRS=()    # both CLIs accept --add-dir DIR
PROMPT=""
PROMPT_FILE=""

usage() {
    echo "Usage: $0 [options] [prompt]"
    echo ""
    echo "Backend: $BACKEND (codex preferred, copilot fallback)."
    echo "copilot default model: $DEFAULT_COPILOT_MODEL (1x multiplier)."
    echo "Use -m to override; on copilot a higher-multiplier model may apply."
    echo ""
    echo "Runs are non-interactive. Each is a fresh one-shot run by default;"
    echo "--resume-thread continues a prior codex session (codex backend)."
    echo ""
    echo "Options:"
    echo "  -m, --model MODEL      Override model (copilot default: $DEFAULT_COPILOT_MODEL)"
    echo "  -a, --allow-tools      Auto-approve tool use (codex: --sandbox workspace-write)"
    echo "  -y, --yolo             Full permissions (codex: bypass approvals + sandbox)"
    echo "  -s, --silent           Silent mode (copilot only; ignored on codex)"
    echo "  -d, --dir DIR          Allow access to directory (can repeat)"
    echo "  -f, --file FILE        Read prompt from file"
    echo "  -o, --output FILE      Write output to file (via tee)"
    echo "  --emit-thread-id FILE  Capture codex thread id from the JSON path (codex only; requires -o)"
    echo "  --resume-thread VALUE  Resume a codex thread (id or file whose first line is the id; codex only; requires -o)"
    echo "  -h, --help             Show this help"
    echo ""
    echo "Examples:"
    echo "  $0 'Analyze the codebase'"
    echo "  $0 -a -f /tmp/prompt.txt"
    echo "  $0 -y -f /tmp/prompt.txt"
}

# Parse arguments
while [[ $# -gt 0 ]]; do
    case $1 in
        -m|--model)
            MODEL="$2"
            MODEL_SET=1
            shift 2
            ;;
        -a|--allow-tools)
            ALLOW_TOOLS=1
            shift
            ;;
        -y|--yolo)
            ALLOW_ALL=1
            shift
            ;;
        -s|--silent)
            SILENT="-s"
            shift
            ;;
        -d|--dir)
            ADD_DIRS+=("--add-dir" "$2")
            shift 2
            ;;
        -f|--file)
            PROMPT_FILE="$2"
            shift 2
            ;;
        -o|--output)
            OUTPUT_FILE="$2"
            shift 2
            ;;
        --emit-thread-id)
            EMIT_THREAD_FILE="$2"
            shift 2
            ;;
        --resume-thread)
            RESUME_VALUE="$2"
            RESUME_SET=1
            shift 2
            ;;
        -h|--help)
            usage
            exit 0
            ;;
        *)
            PROMPT="$1"
            shift
            ;;
    esac
done

# Read prompt from file if specified
if [ -n "$PROMPT_FILE" ]; then
    if [ ! -f "$PROMPT_FILE" ]; then
        echo "ERROR: Prompt file not found: $PROMPT_FILE" >&2
        exit 1
    fi
    if ! PROMPT=$(cat "$PROMPT_FILE" && printf 'x'); then
        echo "ERROR: failed to read prompt file: $PROMPT_FILE" >&2
        exit 1
    fi
    # The 'x' sentinel stops command substitution from stripping the file's
    # trailing newline(s). Deliberate divergence from use-sonnet's
    # sonnet-run.sh, whose own test_sonnet_run.sh T20 (~line 376) pins the
    # OPPOSITE behavior ("Pins (does not change) the pre-existing
    # PROMPT=$(cat "$PROMPT_FILE") read") -- this is not a bug to reconcile.
    PROMPT="${PROMPT%x}"
fi

case "$PROMPT" in
    *[![:space:]]*) ;;
    *)
        echo "ERROR: Prompt required" >&2
        usage >&2
        exit 1
        ;;
esac

if [ -n "${EMIT_THREAD_FILE:-}" ] && [ -z "${OUTPUT_FILE:-}" ]; then
    echo "ERROR: --emit-thread-id requires -o" >&2
    exit 1
fi

if [ -n "${RESUME_SET:-}" ] && [ -z "${OUTPUT_FILE:-}" ]; then
    echo "ERROR: --resume-thread requires -o" >&2
    exit 1
fi

CODEX_TIMEOUT="${AUTOPILOT_CODEX_TIMEOUT:-1800}"
case "$CODEX_TIMEOUT" in
    ""|0*|*[!0-9]*)
        echo "ERROR: AUTOPILOT_CODEX_TIMEOUT must be a positive integer of seconds: $CODEX_TIMEOUT" >&2
        exit 1
        ;;
esac

SANDBOX_MARKER="sandbox_apply: Operation not permitted"
SANDBOX_ERROR="ERROR: codex sandbox cannot start inside the parent Seatbelt sandbox ($SANDBOX_MARKER)"
CAPTURE_CAP=1048576

# Capture dir for either backend: capped stream captures, their fifos and the
# watchdog's timed_out flag. Removed on every exit; a fired watchdog turns the
# exit code into 124.
CAP_DIR=""
cleanup() {
    local rc=$?
    if [ -n "$CAP_DIR" ]; then
        if [ -f "$CAP_DIR/timed_out" ]; then
            echo "ERROR: $BACKEND exceeded AUTOPILOT_CODEX_TIMEOUT" >&2
            rc=124
        fi
        rm -rf "$CAP_DIR"
    fi
    exit "$rc"
}
trap cleanup EXIT

# Build and run command
run_cmd() {
    if [ -n "$OUTPUT_FILE" ]; then
        "$@" 2>&1 | tee "$OUTPUT_FILE"
    else
        "$@"
    fi
}

# Signals the run's whole process group, so tool subprocesses stop with the
# child, and falls back to the child's pid when it has no group of its own. Never
# signals a reaped pid, nor its group unless the group still had members when
# the child was reaped (a live group keeps its id from being reused).
stop_run() {
    local signal="$1" child="$2"
    if [ ! -f "$CAP_DIR/child_exited" ] || [ -f "$CAP_DIR/group_live" ]; then
        kill "-$signal" -- "-$child" 2>/dev/null && return 0
    fi
    [ -f "$CAP_DIR/child_exited" ] || kill "-$signal" "$child" 2>/dev/null || true
}

# True while anything of the run is left: an unreaped child, or descendants
# that keep its process group alive. For the watchdog, which is not the
# child's parent and so reads the markers.
run_alive() {
    [ ! -f "$CAP_DIR/child_exited" ] || kill -0 -- "-$1" 2>/dev/null
}

# Stops the run when a signal ends the runner. The caller's Ctrl-C or tool
# timeout reaches the runner's process group, never the child's own session, so
# the shell that started the child passes it on: TERM, up to 10 s of grace,
# then KILL. It reads no marker file: the main shell may have removed $CAP_DIR.
# $4 names what is left of the run: "child" until the child is reaped, "group"
# when only its process group still has members, "none" when nothing is left.
# Like stop_run, it never signals a reaped pid, which may have a new owner.
# On the codex route capture_run runs in a pipeline element, so a group signal
# ends the main shell at once and only that element runs this function: the
# runner can exit up to 10 s before the backend is dead. A caller must not take
# the runner's exit as proof that the backend has stopped.
abort_run() {
    local child="$1" watchdog="$2" code="$3" left="$4" n=0
    trap '' TERM INT HUP
    kill "$watchdog" 2>/dev/null || true
    [ "$left" != none ] || exit "$code"
    kill -TERM -- "-$child" 2>/dev/null || [ "$left" != child ] || kill -TERM "$child" 2>/dev/null || true
    # bash reaps the child when it exits, so kill -0 sees it go.
    while [ "$n" -lt 50 ] && { kill -0 -- "-$child" 2>/dev/null || { [ "$left" = child ] && kill -0 "$child" 2>/dev/null; }; }; do
        sleep 0.2
        n=$((n + 1))
    done
    if kill -0 -- "-$child" 2>/dev/null; then
        kill -KILL -- "-$child" 2>/dev/null || true
    elif [ "$left" = child ] && kill -0 "$child" 2>/dev/null; then
        kill -KILL "$child" 2>/dev/null || true
    fi
    exit "$code"
}

# Sets the signal traps of the shell that started the child: $1 child, $2
# watchdog, $3 what is left of the run (see abort_run).
arm_abort() {
    trap "abort_run $1 $2 143 $3" TERM
    trap "abort_run $1 $2 130 $3" INT
    trap "abort_run $1 $2 129 $3" HUP
}

# What capture_run does once the child is reaped: $1 child, $2 watchdog, the
# rest the tee and capture jobs. Descendants that outlive the child keep its
# group id reserved. The group mark comes first, so the watchdog never reads an
# exited child whose live group is not marked yet. From then on a signal stops
# that group at most.
finish_capture() {
    local child="$1" watchdog="$2"
    shift 2
    if kill -0 -- "-$child" 2>/dev/null; then
        : > "$CAP_DIR/group_live"
        arm_abort "$child" "$watchdog" group
    else
        arm_abort "$child" "$watchdog" none
    fi
    : > "$CAP_DIR/child_exited"
    # The watchdog stays armed until the capture jobs drain.
    wait "$@" || true
    # A watchdog that fired finishes its TERM, grace and KILL; an idle one is
    # dropped. The signal traps stay set until then, so a signal in the grace
    # does not cancel the KILL.
    if [ -f "$CAP_DIR/timed_out" ]; then
        wait "$watchdog" 2>/dev/null || true
    else
        kill "$watchdog" 2>/dev/null || true
    fi
    trap - TERM INT HUP
}

# Runs "$@" under the AUTOPILOT_CODEX_TIMEOUT watchdog (TERM, then KILL after
# up to 10 s of grace), in its own process group when python3 can start one. Each stream
# reaches the caller in full through fifos and tee, while only its first
# CAPTURE_CAP bytes land on disk in $CAP_DIR/out and $CAP_DIR/err for the
# post-run sandbox marker check. Returns the child's code.
capture_run() {
    local child watchdog out_cap err_cap out_tee err_tee rc=0 launch=()
    # A failed attempt's markers would disarm this attempt's TERM and KILL.
    rm -f "$CAP_DIR/child_exited" "$CAP_DIR/group_live"
    # ponytail: no python3 means no own group, and only the child's pid is signalled.
    if command -v python3 &>/dev/null; then
        launch=(python3 -c 'import os, sys; os.setsid(); os.execvp(sys.argv[1], sys.argv[1:])')
    fi
    { head -c "$CAPTURE_CAP" > "$CAP_DIR/out"; cat > /dev/null; } < "$CAP_DIR/co" &
    out_cap=$!
    { head -c "$CAPTURE_CAP" > "$CAP_DIR/err"; cat > /dev/null; } < "$CAP_DIR/ce" &
    err_cap=$!
    tee "$CAP_DIR/co" < "$CAP_DIR/fo" &
    out_tee=$!
    tee "$CAP_DIR/ce" < "$CAP_DIR/fe" >&2 &
    err_tee=$!
    "${launch[@]}" "$@" <&0 > "$CAP_DIR/fo" 2> "$CAP_DIR/fe" &
    child=$!
    (
        trap 'kill $(jobs -p) 2>/dev/null; exit 0' TERM
        sleep "$CODEX_TIMEOUT" &
        wait
        : > "$CAP_DIR/timed_out"
        # Codex, or a subprocess it left behind, can hold the fifos open; drop
        # the capture jobs instead of waiting for an EOF that may never come.
        kill "$out_tee" "$err_tee" "$out_cap" "$err_cap" 2>/dev/null || true
        stop_run TERM "$child"
        # Up to 10 s of grace, cut short once nothing of the run is left.
        n=0
        while [ "$n" -lt 50 ] && run_alive "$child"; do
            sleep 0.2
            n=$((n + 1))
        done
        ! run_alive "$child" || stop_run KILL "$child"
    ) < /dev/null > /dev/null 2>&1 &
    watchdog=$!
    arm_abort "$child" "$watchdog" child
    wait "$child" || rc=$?
    finish_capture "$child" "$watchdog" "$out_tee" "$err_tee" "$out_cap" "$err_cap"
    return "$rc"
}

# After a zero codex exit, a sandbox marker in the first CAPTURE_CAP bytes of
# stdout or stderr, or anywhere in the caller's -o file, means codex never got
# its sandbox: report it and exit 4.
check_sandbox_marker() {
    local files=("$CAP_DIR/out" "$CAP_DIR/err")
    if [ -n "${OUTPUT_FILE:-}" ] && [ -f "$OUTPUT_FILE" ]; then
        files+=("$OUTPUT_FILE")
    fi
    grep -qF -- "$SANDBOX_MARKER" "${files[@]}" || return 0
    # Start the error on its own line when stderr may lack a final newline.
    if [ -s "$CAP_DIR/err" ] && { [ $(( $(wc -c < "$CAP_DIR/err") )) -ge "$CAPTURE_CAP" ] ||
        [ -n "$(tail -c 1 "$CAP_DIR/err")" ]; }; then
        echo >&2
    fi
    echo "$SANDBOX_ERROR" >&2
    exit 4
}

# Resolves --resume-thread's VALUE to a codex resume id: if VALUE names a
# readable file, the id is that file's first line, stripped of surrounding
# whitespace; otherwise VALUE itself is the id.
resolve_resume_id() {
    local value="$1" first_line
    if [ -f "$value" ] && [ -r "$value" ]; then
        first_line=$(head -n 1 "$value")
        first_line="${first_line#"${first_line%%[![:space:]]*}"}"
        first_line="${first_line%"${first_line##*[![:space:]]}"}"
        printf '%s' "$first_line"
    else
        printf '%s' "$value"
    fi
}

# Finalizes a completed codex JSON-path run: when the run captured no
# thread.started, backfills EMIT_THREAD_FILE from fallback_id on a zero exit
# (else warns on the fresh path only; a failed resume attempt stays silent for
# run_codex_resume's single fallback warning), and on a zero exit cats
# OUTPUT_FILE to stdout for tee-parity.
# Split out of run_codex_json_path to keep it under the 50-line limit.
finalize_codex_json_run() {
    local codex_exit="$1" fallback_id="$2"

    if [ -n "${EMIT_THREAD_FILE:-}" ] && [ ! -s "$EMIT_THREAD_FILE" ]; then
        if [ "$codex_exit" -eq 0 ] && [ -n "$fallback_id" ]; then
            printf '%s' "$fallback_id" > "$EMIT_THREAD_FILE"
        elif [ -z "$fallback_id" ]; then
            # Fresh path (no resume): a missing thread.started genuinely means
            # the id was not captured, and no fallback follows.
            echo "WARNING: no thread.started event; thread id not captured" >&2
        fi
        # Failed resume attempt (fallback_id set, codex_exit != 0): stay silent.
        # run_codex_resume emits the single "resume failed; retrying fresh"
        # warning, and the fresh fallback re-attempts capture.
    fi

    if [ "$codex_exit" -eq 0 ]; then
        if [ -s "$OUTPUT_FILE" ]; then
            cat "$OUTPUT_FILE"
        else
            echo "WARNING: codex exited 0 but wrote no output" >&2
        fi
    fi
}

# Runs `"$@" --json --output-last-message "$OUTPUT_FILE" -`, feeding the prompt
# to the child on stdin (that is what the trailing `-` positional selects), so
# no prompt byte is ever parsed as an option.
# Consumes codex's JSONL stream: captures the thread id (when
# EMIT_THREAD_FILE is set) from the thread.started event, prints a
# `codex-event: <type>` liveness marker per line to stderr, never leaks raw
# JSONL onto stdout, and on a zero exit cats OUTPUT_FILE to stdout for
# tee-parity. Returns codex's real exit code. Shared by the fresh and resume
# argv paths, which both need this identical JSON-stream handling.
#
# Optional leading `--fallback-id VALUE` flag: a resume's own thread id,
# unchanged by resume. If given and the run exits 0 with no thread.started
# captured, VALUE is written to EMIT_THREAD_FILE instead, and the "not
# captured" warning is suppressed (we did recover the id). Unused (and
# byte-identical to before) on the fresh path, which never passes it.
run_codex_json_path() {
    local fallback_id=""
    if [ "$1" = "--fallback-id" ]; then
        fallback_id="$2"
        shift 2
    fi

    if [ -n "${EMIT_THREAD_FILE:-}" ]; then
        # Truncate any stale capture first so a run with no thread.started
        # leaves no old id behind.
        : > "$EMIT_THREAD_FILE"
    fi

    local line type tid codex_exit
    set +e
    printf '%s' "$PROMPT" | capture_run "$@" --json --output-last-message "$OUTPUT_FILE" - | \
    while IFS= read -r line; do
        case "$line" in
            *'"type":"'*)
                type="${line#*\"type\":\"}"
                type="${type%%\"*}"
                ;;
            *)
                type="?"
                ;;
        esac
        if [ -n "${EMIT_THREAD_FILE:-}" ] && [ "$type" = "thread.started" ]; then
            case "$line" in
                *'"thread_id":"'*)
                    tid="${line#*\"thread_id\":\"}"
                    tid="${tid%%\"*}"
                    printf '%s' "$tid" > "$EMIT_THREAD_FILE"
                    ;;
            esac
        fi
        echo "codex-event: $type" >&2
    done
    codex_exit=$?
    set -e

    finalize_codex_json_run "$codex_exit" "$fallback_id"

    return "$codex_exit"
}

run_codex() {
    # Map permission flags to codex sandbox policy.
    local sandbox=()
    if [ -n "$ALLOW_ALL" ]; then
        sandbox=(--dangerously-bypass-approvals-and-sandbox)
    elif [ -n "$ALLOW_TOOLS" ]; then
        sandbox=(--sandbox workspace-write)
    else
        sandbox=(--sandbox read-only)
    fi

    local model=()
    [ -n "$MODEL_SET" ] && model=(-m "$MODEL")

    # Resolve --resume-thread (if given) to a usable resume id. Anything that
    # keeps resume from being viable (empty/unreadable id, or --add-dir -
    # which `codex exec resume` rejects) drops straight to the fresh JSON
    # path; resume is never attempted in those cases.
    local resume_id=""
    if [ -n "${RESUME_SET:-}" ]; then
        resume_id=$(resolve_resume_id "$RESUME_VALUE")
        if [ -z "$resume_id" ]; then
            echo "WARNING: --resume-thread id empty/unreadable; starting fresh session" >&2
        elif [ "${#ADD_DIRS[@]}" -gt 0 ]; then
            echo "WARNING: --add-dir is not supported on resume; starting fresh session" >&2
            resume_id=""
        fi
    fi

    if [ -z "${EMIT_THREAD_FILE:-}" ] && [ -z "${RESUME_SET:-}" ]; then
        printf '%s' "$PROMPT" | run_cmd capture_run codex exec --skip-git-repo-check "${model[@]}" "${sandbox[@]}" "${ADD_DIRS[@]}" -
        return
    fi

    if [ -n "$resume_id" ] && run_codex_resume "$resume_id" "${model[@]}"; then
        return 0
    fi
    # A resume the watchdog stopped gets no second full-length fresh run.
    [ ! -f "$CAP_DIR/timed_out" ] || return 124

    run_codex_json_path codex exec --skip-git-repo-check "${model[@]}" "${sandbox[@]}" "${ADD_DIRS[@]}"
}

# Runs the resume attempt for run_codex(): resume argv (forced read-only via
# -c, since `codex exec resume` rejects -s/--sandbox), FIX-1 thread-id
# backfill via run_codex_json_path's --fallback-id, and the single bounded
# fallback warning on failure. Returns 0 on a successful resume; non-zero
# otherwise, signaling run_codex() to retry on the fresh JSON path.
run_codex_resume() {
    local resume_id="$1"
    shift
    local model=("$@")
    local resume_sandbox=(-c sandbox_mode=read-only)

    local rc=0
    run_codex_json_path --fallback-id "$resume_id" \
        codex exec resume "$resume_id" --skip-git-repo-check "${model[@]}" "${resume_sandbox[@]}" || rc=$?
    if [ "$rc" -eq 0 ]; then
        return 0
    fi
    # Bounded fallback: exactly one retry on the fresh JSON path, whose exit
    # code becomes codex-run.sh's own.
    echo "WARNING: codex resume failed (exit $rc); retrying with a fresh session" >&2
    return "$rc"
}

run_copilot() {
    if [ -n "${EMIT_THREAD_FILE:-}" ]; then
        echo "WARNING: --emit-thread-id requires the codex backend; running one-shot" >&2
    fi

    if [ -n "${RESUME_SET:-}" ]; then
        echo "WARNING: --resume-thread requires the codex backend; running one-shot" >&2
    fi

    local model="${MODEL:-$DEFAULT_COPILOT_MODEL}"
    local allow_tools=""
    local allow_all=""
    [ -n "$ALLOW_TOOLS" ] && allow_tools="--allow-all-tools"
    [ -n "$ALLOW_ALL" ] && allow_all="--allow-all"

    # Headless (-p) dispatch: guard child stdin so an unattended background
    # run can never hang on a child reading the inherited stdin (PRD 00040
    # hang class). PRD 00040 guarded the codex paths; this fallback was the
    # one invocation still unguarded (closed by PRD 00042). It runs under the
    # same watchdog as codex, so AUTOPILOT_CODEX_TIMEOUT bounds it too.
    run_cmd capture_run copilot --model "$model" $allow_tools $allow_all $SILENT "${ADD_DIRS[@]}" -p "$PROMPT" < /dev/null
}

if [ "$BACKEND" = "codex" ]; then
    # Preflight: on macOS, unless -y bypasses the codex sandbox or the prompt
    # inlines its files, probe once that a nested Seatbelt sandbox can start.
    if [ -z "$ALLOW_ALL" ] && [ "$(uname -s)" = "Darwin" ]; then
        case "$PROMPT" in
            *"INLINED BELOW"*) ;;
            *)
                if ! "${AUTOPILOT_SANDBOX_EXEC:-/usr/bin/sandbox-exec}" -p "(version 1)(allow default)" /usr/bin/true \
                    < /dev/null > /dev/null 2>&1; then
                    echo "$SANDBOX_ERROR" >&2
                    exit 3
                fi
                ;;
        esac
    fi
    CAP_DIR=$(mktemp -d "${TMPDIR:-/tmp}/codex-run.XXXXXX")
    mkfifo "$CAP_DIR/fo" "$CAP_DIR/fe" "$CAP_DIR/co" "$CAP_DIR/ce"
    run_codex
    check_sandbox_marker
else
    CAP_DIR=$(mktemp -d "${TMPDIR:-/tmp}/codex-run.XXXXXX")
    mkfifo "$CAP_DIR/fo" "$CAP_DIR/fe" "$CAP_DIR/co" "$CAP_DIR/ce"
    run_copilot
fi
