# Shared helpers for the GPT-OSS-120B (UvA API) AppWorld jobs. Sourced, not run. Reuses common.sh unchanged (step markers, official
# evaluation, result copying). CPU jobs: AppWorld itself runs on the node, the model is the hosted API.
# The API key is NOT read here: run_appworld_uva.py reads ~/.config/ace/uva.env inside Python. Never `source` that file before sbatch.

source $HOME/ir2-ACE/replication/appworld/jobs/common.sh

# Settings (user choices 2026-11-30; recorded in each run's run_config.json through the jsonnet config)
export SERVED_MODEL=gpt-oss-120b
export REASONING_EFFORT=${REASONING_EFFORT:-medium}
export GEN_MAX_TOKENS=${GEN_MAX_TOKENS:-8192}
export API_MAX_RETRIES=${API_MAX_RETRIES:-8}
export API_RETRY_SECONDS=${API_RETRY_SECONDS:-30}
export MAX_MODEL_LEN=${UVA_MAX_MODEL_LEN:-120000}   # forced: env.sh (sourced above) already exports 32768 for the Qwen jobs, so a ":-" default would keep it
export NPROC=${UVA_NPROC:-8}                       # forced for the same reason as MAX_MODEL_LEN: common.sh already set NPROC=16 for the Qwen jobs (parallel tasks in evaluation runs; adaptation is always 1)

uva_setup_run() {      # uva_setup_run LABEL  -> ROOT, OUT, MARK, RUN (RUN goes through the API wrapper)
    setup_run "$1"
    RUN="$PYAW -m replication.appworld.run_appworld_uva --root $ROOT --model $SERVED_MODEL"
    echo "settings: effort=$REASONING_EFFORT max_tokens=$GEN_MAX_TOKENS retries=${API_MAX_RETRIES}x${API_RETRY_SECONDS}s context=$MAX_MODEL_LEN nproc=$NPROC" | tee -a $ROOT/timeline.txt
}

uva_canary_check() {   # 2 baseline tasks + 1 ground-truth adaptation task; abort a long job on infrastructure problems
    local croot=$ROOT/canary
    local W="$PYAW -m replication.appworld.run_appworld_uva --root $croot --model $SERVED_MODEL"
    $W --config uva_react_baseline --name canary_base --dataset train --stride 45 --seed 0 || return 1
    $W --config uva_ace_adapt_gt --name canary_gt --stride 90 --seed 0 || return 1
    $PYAW -m replication.appworld.report $croot/experiments/outputs/canary_base/run \
        $croot/experiments/outputs/canary_gt/run --gate
}

uva_cleanup() {
    trap - EXIT TERM
    kill $(jobs -p) 2>/dev/null
    keep_results $KEEP_NAME
    $PYAW -m replication.appworld.api_stats $ROOT --scan-key > $REPO/replication/appworld/reports/$KEEP_NAME/api_stats.txt 2>&1
}
