# Shared settings and the vLLM helpers, sourced by every job (not run directly).

export REPO=$HOME/ir2-ACE
export ACE_SCRATCH=/scratch-shared/$USER/ace
export PY=$REPO/.venv/bin/python
export VLLM_SIF=${VLLM_SIF:-/projects/2/managed_datasets/containers/vllm/vllm-0.19.0.sif}

# Compute nodes have no internet: tiktoken's encoding is cached once from a login node (see README).
export TIKTOKEN_CACHE_DIR=$HOME/.cache/ace-tiktoken
export HF_HUB_OFFLINE=1
export PYTHONUNBUFFERED=1

# Pinned inference settings (the "fixed checkpoint / precision / context" the TA asked for).
export MAX_MODEL_LEN=${MAX_MODEL_LEN:-32768}
export DTYPE=bfloat16

# serve_vllm MODEL_DIR SERVED_NAME LOG_FILE [extra vllm args...]
# Starts the OpenAI-compatible server in the background and blocks until it is healthy.
serve_vllm() {
    local model_dir=$1 name=$2 log=$3
    shift 3
    nvidia-smi --query-gpu=name,memory.total,memory.free --format=csv > "$log.gpu" 2>&1 || true
    cat "$log.gpu"
    PORT=$((20000 + SLURM_JOB_ID % 20000))
    export LOCAL_VLLM_URL=http://localhost:$PORT/v1
    apptainer exec --nv -B /scratch-shared/$USER "$VLLM_SIF" \
        vllm serve "$model_dir" --served-model-name "$name" \
        --dtype $DTYPE --max-model-len $MAX_MODEL_LEN --gpu-memory-utilization 0.90 \
        --generation-config vllm --seed 0 --host 127.0.0.1 --port $PORT --uvicorn-log-level warning "$@" \
        > "$log" 2>&1 &
    VLLM_PID=$!
    trap stop_vllm EXIT

    local waited=0
    until curl -sf http://localhost:$PORT/health > /dev/null; do
        if ! kill -0 $VLLM_PID 2>/dev/null; then echo "vLLM died during startup, see $log"; exit 1; fi
        if [ $waited -ge 1200 ]; then echo "vLLM not ready after 20 min, see $log"; exit 1; fi
        sleep 10; waited=$((waited + 10))
    done
    echo "vLLM ready at $LOCAL_VLLM_URL after ${waited}s"
}

stop_vllm() {
    [ -n "$VLLM_PID" ] && kill $VLLM_PID 2>/dev/null
    sleep 5
    [ -n "$VLLM_PID" ] && kill -9 $VLLM_PID 2>/dev/null
    return 0
}

# keep_results RUN_DIR NAME: copy small outputs (summaries, playbooks) to the persistent repo.
keep_results() {
    mkdir -p "$REPO/replication/reports/$2"
    rsync -a --exclude detailed_llm_logs --exclude 'ace_run_*' "$1"/ "$REPO/replication/reports/$2"/
}
