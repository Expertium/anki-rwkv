# Small (w64) state-quant decay: porting the row55 recipe

Status 2027-01-01. Andrew's brief: train Small with the current best recipe, but with state
quantization in the decay stage (the Downloads `row55_l2i8s4e1c_bundle` recipe: low-rank card/note
state factors, int4 token shifts, E1 tail-energy penalty), and sweep a few recipes (rank 2 vs 1,
int4 vs int8 factors) to see which state format keeps LogLoss while shrinking the state further.

## Geometry: row55 -> Small w64

row55 was a 1-head, K=32 model: card stream 1 layer, note stream 3 layers.
Small w64 (`expertium/variants.py` preset `"w64"`) is d_model 64, 4 heads x 16 (`H=4, K=16`),
stream layers card 2 / deck 4 / note 1 / preset 3 / user 3. Per layer the deployed state is the
WKV matrix `H x K x K` = 1,024 values plus the token-shift vector x_shift = 64 values (`C = 64`).

row55 bits (per layer): `2 * rank * K_old * factor_bits + 64 * shift_bits`, with K_old=32,1 head.
w64 analog (per layer): `H * 2 * rank * K * factor_bits + C * shift_bits`
= `4 * 2 * rank * 16 * fb + 64 * sb` (`= 128*rank*fb + 64*sb` per layer), times the layer count.

## What already exists in this repo

- `expertium/model/rwkv_ops.py`: `fake_quant_state` (int-N full state), `fake_lowrank_state`
  (per-step rank-r SVD truncation + optional int-N factor quant, STE; the QAT analog of the
  Rust deploy `lowrank_roundtrip`), `quant_aware_rwkv7` (per-step reference WKV with the state
  round-tripped each step). Wired in `expertium/model/rwkv_model.py` (~line 433): when
  `state_qmax != inf` or `state_lowrank_rank > 0` the time mixer calls `quant_aware_rwkv7`
  (requires `RWKV_NO_JIT=1`; on the fast kernel path these knobs are ignored).
- `expertium/architecture.py` (the legacy iter36 config only) parsed `RWKV_QAT_SCOPE`
  (`card:int8,note:int8`) and `RWKV_QAT_LOWRANK_SCOPE` (`card:2:int8,note:1:int8`) and set
  `state_qmax` / `state_lowrank_rank` / `state_lowrank_fqmax` on its streams.

## Added 2027-01-01 (uncommitted experiment code, expertium/variants.py)

`_qat_env()` in `expertium/variants.py`, called by `w80_config` (so both `w64` and `w80` presets):
same env syntax, per stream short name (`card`, `deck`, `note`, `preset`, `user`).
`RWKV_QAT_LOWRANK_SCOPE` takes precedence over `RWKV_QAT_SCOPE` per stream, as in architecture.py.
Env unset -> config identical to before (checked: all streams inf / rank 0).

    RWKV_NO_JIT=1 RWKV_QAT_LOWRANK_SCOPE="card:2:int8,note:1:int8" ... (w64 preset in --extra-options)

## Still to implement for the full row55 recipe

1. Token-shift quant (int4 shifts): the w64 mixer shifts by `torch.gather(x, time_shift_select_BT)`
   (no explicit recurrent shift vector in the training forward); the Rust state stores x_shift
   (and channel_shift for channel-mix layers) quantized. Needs a `fake_quant_shift` on the
   gathered x_shift per (batch, time, layer) with a per-vector absmax scale at the chosen bits
   (`RWKV_QAT_SHIFT_SCOPE=card:int4,...`).
2. E1 tail-energy penalty: `sum_{i>r} sigma_i^2 / sum_i sigma_i^2` per (B, H), added to the loss,
   sampled every `RWKV_QAT_TAIL_STRIDE` steps (`RWKV_QAT_TAIL_PENALTY=1.0`). `quant_aware_rwkv7`
   already runs `torch.linalg.svd` inside `fake_lowrank_state`; the penalty needs it returned or
   accumulated on the module and added by the trainer.
3. Per-stream bit accounting for the budget table (so a recipe's card/note bits are known before
   training).

## State bits, Small w64 (bytes, at 16+ answers; no framing)

| recipe (stream-wide)              | card  | note  | vs shipped card/note | vs Big f32 card/note |
|-----------------------------------|-------|-------|----------------------|----------------------|
| rank 2, int8 factors, int4 shifts | 576 B | 288 B | 37.9% / 21.9%        | 1.1% / 0.8%          |
| rank 2, int8 factors, int8 shifts | 640 B | 320 B | 42.1% / 24.3%        | 1.2% / 0.9%          |
| rank 1, int8 factors, int4 shifts | 320 B | 160 B | 21.0% / 12.2%        | 0.6% / 0.5%          |
| rank 1, int8 factors, int8 shifts | 384 B | 192 B | 25.2% / 14.6%        | 0.7% / 0.6%          |
| rank 2, int4 factors, int4 shifts | 320 B | 160 B | 21.0% / 12.2%        | 0.6% / 0.5%          |
| rank 1, int4 factors, int4 shifts | 192 B |  96 B | 12.6% /  7.3%        | 0.4% / 0.3%          |
| rank 4, int8 factors, int8 shifts | 1,152 B | 576 B | 75.7% / 43.8%       | 2.2% / 1.7%          |

References: shipped Small compact state card 1,521 B / note 1,315 B (docs/SMALL_MODEL_INTEGRATION.md);
unquantized Big (float32, 2.76M model) card 52,224 B / note 34,816 B; Small float32 8,960 / 4,608 B.
The row55 baseline plan maps to the first row: card rank 2 int8 + note rank 1 int8 + int4 shifts.

## Data and the training path

- Private dataset (downloaded to C:\Users\Andrew\anki-revlogs-private, main snapshot 2027-01-01):
  11,519 donors, 34,561 files, 25.8 GB; layout cards/, decks/, revlogs/, splits.json (same
  donations layout). splits.json: train 8,499 / stopping 302 / test 704 / left_out 748 / new 1,266.
- docs/HF_DATASETS.md: the frozen tag `2026-12-26` (10,281 donors, 9,526 used) is the copy the
  first MIT models were trained on. Use that tag (or the matching donor list) to reproduce MIT
  Small's 8,526 train donors.
- Training reads the answer-time layout (`review_time` dropped; `day_offset` and
  `elapsed_seconds` are already there in the HF parquet).
- MIT Small recipe: branch origin/sm234-read, `artifacts/small-model/sm247/` (design.md, chain.py,
  cooldown.py, prepare.py, mit_data.py, rwkv_settings.py): Small from zero on donations only,
  6 constant epochs then a 2-epoch long cooldown; SM247 took 56.9 h on the operator's GPU
  (~86k reviews/s for Small training, ~28.7k in cooldown on 819.6M reviews per pass).
- Local machine: RTX 4070 12 GB, C: 87 GB free (F: 2.28 TB free). No 10-epoch Small checkpoint,
  no data/ dir and no wt/ workspaces exist in this clone (all on the operator's machine).

## Open points for Andrew

- Which checkpoint to decay from: there is no 10-epoch Small checkpoint on this machine. Options:
  start the decay from the released Small `artifacts/models/sm72e25/master.pth`, or retrain
  Small from zero on the private dataset first (local RTX 4070: days).
- Whether to run the QAT decay on the private/donations data (as MIT Small) or on the 10k
  dataset the released Small was trained on.

## Update (after Andrew's 14:50 instructions)

- Own experiments only, Small only. The other researcher's plan/queue/upstream data is not used
  by our page or our runs; we only reuse his code.
- Plan: retrain Small (w64) from zero on the machine GPU (RTX 4070 12 GB; repo .venv torch
  2.9.1+cu128 sees CUDA) on the private dataset (default: the downloaded main snapshot,
  C:\Users\Andrew\anki-revlogs-private), then QAT state-quant decay recipes.
- Data reader `rwkv/data_processing.py::get_rwkv_data` needs revlogs/user_id=N/data.parquet with
  day_offset, duration, rating, elapsed_days, elapsed_seconds (the HF private parquet has them);
  review_time is not used, so no conversion is needed for a training read.
- Trainer entry for a from-zero pass is still to be adapted: `scripts/expertium_decay.py`
  (run/smoke, protocol.json + decay.json, architecture w64) on the sm234-read branch is tied to
  the operator's harness (r01_queue.py, a sm174-run worktree, templates); a local runner script
  that writes protocol.json/decay.json for the private dataset has to be built.
- Page data: pages/data/small-factory.json (runs, current, next) is ours and is edited when our
  runs start/finish.


## Run watcher (added 2027-01-01)

`scripts/run_watcher.py --run artifacts/small-runs/s01` polls each epoch's
`result.json` (`running` -> `evaluating` -> `complete`/`failed`) under
`<run>/epoch-NN/expertium/E89-F65e-F77a/`, and sends one Discord message per finished epoch
(via `scripts/discord_notify.py`, the discord-MCP venv python, target Clanki, sender "RWKV research"),
which wakes this session. If the `small_run.py run` process is gone while epochs remain, it
relaunches it and says so; on a failed/stopped epoch it reports and stops; after the last epoch it
sends one "ALL EPOCHS DONE" message and exits. State: `<run>/watcher_state.json`, log
`<run>/watcher.log`. Started via WMI (Win32_Process.Create) so it survives a Goose restart.
