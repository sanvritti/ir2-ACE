# Shared helpers for the AppWorld full-run jobs (sourced, not run directly).
#   step NAME cmd...   run a step once; a finished step leaves a marker so a resubmitted job skips it
#   canary_check       2 baseline tasks + 1 no-GT adaptation task on the live server; abort the job on infrastructure problems
#   keep_results       copy the small results to the repository and compress the per-task logs

source $HOME/ir2-ACE/replication/jobs/env.sh
cd $REPO
export LITELLM_LOCAL_MODEL_COST_MAP=True      # compute nodes have no internet
PYAW=$REPO/.venv-appworld/bin/python
SEED_PLAYBOOK=$REPO/ace-appworld/experiments/playbooks/appworld_initial_playbook.txt
NPROC=${NPROC:-16}

setup_run() {   # setup_run LABEL  -> ROOT, OUT, MARK
    LABEL=$1
    ROOT=$ACE_SCRATCH/appworld_$LABEL            # fixed path so a resubmission continues in the same place
    OUT=$ROOT/experiments/outputs
    MARK=$ROOT/.done
    mkdir -p $MARK $ACE_SCRATCH/logs
    RUN="$PYAW -m replication.appworld.run_appworld --root $ROOT $EXTRA_ARGS"   # EXTRA_ARGS only used by rehearsals
}

step() {
    local name=$1; shift
    if [ -f $MARK/$name ]; then echo "[skip]  $name"; return 0; fi
    echo "[start] $name $(date +%F_%T)" | tee -a $ROOT/timeline.txt
    "$@" &                                        # background + wait so a TERM signal can interrupt us
    wait $!
    local code=$?
    if [ $code -ne 0 ]; then echo "[FAILED] $name (exit $code) $(date +%T)" | tee -a $ROOT/timeline.txt; return $code; fi
    touch $MARK/$name
    echo "[done]  $name $(date +%F_%T)" | tee -a $ROOT/timeline.txt
}

canary_check() {
    local croot=$ROOT/canary
    $PYAW -m replication.appworld.run_appworld --root $croot --config react_baseline --name canary_base \
        --dataset train --stride 45 --seed 0 || return 1
    $PYAW -m replication.appworld.run_appworld --root $croot --config ace_adapt_nogt --name canary_nogt \
        --stride 90 --seed 0 || return 1
    $PYAW -m replication.appworld.report $croot/experiments/outputs/canary_base/run \
        $croot/experiments/outputs/canary_nogt/run --gate
}

official() {    # official NAME DATASET   (OFFICIAL_ARGS="--partial" only in rehearsals)
    $PYAW -m replication.appworld.official_eval --root $ROOT --name $1 --dataset $2 $OFFICIAL_ARGS
}

keep_results() {   # keep_results DEST_NAME
    # Small files only, so the GPU allocation ends quickly. The big per-task logs stay in $OUT on scratch;
    # pack them later on a CPU node (see REPLICATION.md), before the 14-day scratch cleanup.
    local dest=$REPO/replication/appworld/reports/$1
    mkdir -p $dest
    for d in $OUT/*/run; do
        [ -d $d ] || continue
        n=$(basename $(dirname $d))
        $PYAW -m replication.appworld.report $d > /dev/null 2>&1
        mkdir -p $dest/$n; rsync -a --exclude attempts $d/ $dest/$n/
    done
    cp -f $ROOT/timeline.txt $ROOT/selected_playbook.txt $ROOT/selected_playbook.txt.json $dest/ 2>/dev/null
    cp -f $ACE_SCRATCH/logs/vllm_aw_${LABEL}_*.log.gpu $dest/ 2>/dev/null
    echo "kept results in $dest ($(du -sh $dest | cut -f1)); per-task logs remain in $OUT"
}

cleanup() {
    trap - EXIT TERM
    kill $(jobs -p) 2>/dev/null
    keep_results $KEEP_NAME
    stop_vllm
}
