#!/usr/bin/env python
"""Small-only training runs on the private revlog snapshot.

A copy of the prepare step of scripts/run_full_training.py wired to the private donations
export (data/private-answer-time, splits.json groups) instead of the public 10k export.
Epoch running, checkpoints and resume are reused unchanged from scripts/run_full_training.py.

  prepare --run DIR [--epochs N] [--seed S] [--extra-options JSON] [--quick N]
  run --run DIR
  epoch --run DIR --epoch N
  latest --run DIR
"""
from argparse import ArgumentParser
from datetime import datetime, timezone
import json
import multiprocessing
import random
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.run_full_training import (  # noqa: E402
    atomic_json, epoch_result, label_job, latest_weights, run_all, run_epoch,
)
from scripts.training_exclusion import training_config  # noqa: E402

DATASET = "data/private-answer-time"
REVISION = "hf-private-main-20270101"
TRACK = "E89-F65e-F77a"
PLAN = "artifacts/retraining/gpu-retrain-r01/plans/iteration-0090-claude.json"


def review_counts(users):
    import pyarrow.parquet as pq
    base = ROOT / DATASET / "revlogs"
    return {u: pq.ParquetFile(base / f"user_id={u}" / "data.parquet").metadata.num_rows for u in users}


def prepare(run, epochs, seed, extra_options, final_decay_epochs, quick_size):
    splits = json.loads((ROOT / DATASET / "splits.json").read_text(encoding="utf-8"))
    train = sorted(splits["train"])
    validation = sorted(splits["stopping"])
    final_test = sorted(splits["test"])
    counts = review_counts(train + validation + final_test)
    quick = sorted(random.Random(seed + 1).sample(validation, quick_size))
    run.mkdir(parents=True, exist_ok=True)
    plan = json.loads((ROOT / PLAN).read_text())
    options = plan["case_options_by_model"]["expertium"][TRACK]
    dropped = []
    if extra_options:
        from scripts.expertium_options import compatible_options
        options, dropped = compatible_options({**options, **extra_options})
    toml = run / "labels.toml"
    toml.write_text(f'DATA_PATH = "{DATASET}"\nLABEL_FILTER_LMDB_PATH = "{(run / "label-db").relative_to(ROOT).as_posix()}"\n'
                    'LABEL_FILTER_LMDB_SIZE = 10_000_000_000\nALGO = "FSRS-6"\nSHORT = true\nSECS = true\n'
                    f'USER_START = {min(counts)}\nUSER_END = {max(counts) + 1}\nPROCESSES = 8\n', encoding="utf-8")
    config = {"created_utc": datetime.now(timezone.utc).isoformat(), "dataset_path": DATASET, "dataset_revision": REVISION,
              "model": "expertium", "track": TRACK, "options": options, "epochs": epochs, "split_seed": seed,
              "slice_percent": 100,
              "split": "splits.json groups of the private snapshot: train (8,499 donors), stopping (302 validation), test (704 final test)",
              "train_users": train, "validation_users": validation, "quick_validation_users": quick,
              "final_test_users": final_test, "preserved_final_test_users": [],
              "review_counts": {str(user): counts[user] for user in counts},
              "training_reviews_per_epoch": sum(counts[user] for user in train),
              "evaluation": {"quick": "after every non-final epoch on quick_validation_users",
                             "final": "after the final epoch on validation_users and final_test_users (reported separately)"},
              "lr": "AdamW peak 7e-4, warmup, then constant (R01 schedule)",
              "final_decay_epochs": final_decay_epochs}
    if extra_options:
        config.update(extra_options=extra_options, dropped_width32_options=dropped)
    config = training_config(config)
    atomic_json(run / "run.json", config)
    started = time.time()
    users = validation + final_test
    with multiprocessing.Pool(8) as pool:
        for done, _ in enumerate(pool.imap_unordered(label_job, [(str(toml), user) for user in users], chunksize=4), 1):
            if done % 100 == 0:
                print(f"[labels] {done}/{len(users)} users", flush=True)
    print(json.dumps({"run": run.relative_to(ROOT).as_posix(), "train": len(train), "validation": len(validation),
                      "final_test": len(final_test), "quick": len(quick),
                      "training_reviews_per_epoch": config["training_reviews_per_epoch"],
                      "label_seconds": round(time.time() - started)}))


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("prepare", "run", "epoch", "latest"))
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--epoch", type=int)
    parser.add_argument("--epochs", type=int, default=10)
    parser.add_argument("--seed", type=int, default=20270101)
    parser.add_argument("--quick", type=int, default=60)
    parser.add_argument("--extra-options", type=json.loads, default=None)
    parser.add_argument("--final-decay-epochs", type=float, default=0.0)
    args = parser.parse_args()
    run = (ROOT / args.run).resolve()
    if not run.is_relative_to(ROOT / "artifacts"):
        parser.error("Run directory must be under artifacts/")
    if args.command == "prepare":
        prepare(run, args.epochs, args.seed, args.extra_options, args.final_decay_epochs, args.quick)
        return 0
    if args.command == "run":
        return run_all(run)
    if args.command == "epoch":
        return run_epoch(run, args.epoch)
    return latest_weights(run)


if __name__ == "__main__":
    raise SystemExit(main())
