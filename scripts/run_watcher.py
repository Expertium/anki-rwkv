#!/usr/bin/env python
"""Wake the agent when a Small training run finishes an epoch, fails or finishes.

Watches <run>/epoch-NN/<model>/<track>/result.json (status running -> evaluating -> complete) and
sends a Discord message through scripts/discord_notify.py (the Discord MCP venv python), which
wakes this session. If the run process is no longer alive and epochs remain, it relaunches
`scripts/small_run.py run --run <run>` (pass --no-restart to disable).

  python scripts/run_watcher.py --run artifacts/small-runs/s01 [--interval 60] [--once]
"""
import argparse
import json
import subprocess
import sys
import time
import traceback
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DISCORD_PY = Path(r"C:\Users\Andrew\goose-discord-mcp\.venv\Scripts\python.exe")
NOTIFY = ROOT / "scripts" / "discord_notify.py"


def notify(text):
    try:
        subprocess.run([str(DISCORD_PY), str(NOTIFY), text], timeout=120, check=False)
    except Exception:
        pass


def alive(run_rel):
    """True while a python process runs small_run.py run for this run."""
    ps = ("Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | Where-Object { $_.CommandLine -like '*small_run.py*' "
          f"-and $_.CommandLine -like '*{run_rel}*' -and $_.CommandLine -like '* run *' }} | Measure-Object | "
          "Select-Object -ExpandProperty Count")
    out = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True, timeout=120)
    try:
        return int(out.stdout.strip() or "0") > 0
    except ValueError:
        return True


def launch(run_rel, log_path):
    log = open(log_path, "ab")
    flags = 0x00000008 | 0x00000200  # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
    p = subprocess.Popen([sys.executable, "-u", "-X", "utf8", str(ROOT / "scripts" / "small_run.py"), "run", "--run", run_rel],
                         cwd=str(ROOT), stdout=log, stderr=subprocess.STDOUT, creationflags=flags)
    return p.pid


def epoch_message(run_rel, epoch, epochs, report):
    ev = report.get("evaluation") or {}
    curve = ev.get("curve_log_loss_user_average")
    instant = ev.get("instant_log_loss_user_average")
    secs = report.get("training_seconds")
    rps = report.get("reviews_per_second")
    parts = [f"{run_rel} epoch {epoch}/{epochs} {report.get('status')}"]
    if curve is not None or instant is not None:
        parts.append(f"curve {curve:.5f} instant {instant:.5f} (user-avg log loss)"
                     if curve is not None and instant is not None else f"curve={curve} instant={instant}")
    if ev.get("curve_labels") is not None:
        parts.append(f"labels curve={ev.get('curve_labels')} instant={ev.get('instant_labels')}")
    if secs is not None:
        parts.append(f"{secs / 60:.0f} min" + (f", {rps:.0f} rev/s" if rps else ""))
    if report.get("error"):
        parts.append(f"error: {report.get('error')}")
    return " | ".join(parts)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", default="artifacts/small-runs/s01")
    ap.add_argument("--interval", type=float, default=60.0)
    ap.add_argument("--once", action="store_true")
    ap.add_argument("--no-restart", action="store_true")
    args = ap.parse_args()
    run_rel = args.run.replace("\\", "/")
    run = ROOT / run_rel
    state_path = run / "watcher_state.json"
    log_path = run / "watcher.log"

    def log(text):
        try:
            with open(log_path, "a", encoding="utf-8") as fh:
                fh.write(f"{datetime.now(timezone.utc).isoformat()} {text}\n")
        except OSError:
            pass  # e.g. PermissionError on watcher.log must never stop the watcher

    state = {"notified": {}, "finished_notified": False, "relaunches": 0}
    if state_path.exists():
        state.update(json.loads(state_path.read_text(encoding="utf-8")))

    def save():
        state_path.write_text(json.dumps(state, indent=1), encoding="utf-8")

    while True:
        try:
            cfg = json.loads((run / "run.json").read_text(encoding="utf-8"))
            epochs, model, track = int(cfg["epochs"]), cfg["model"], cfg["track"]
            reports, latest = {}, 0
            for e in range(1, epochs + 1):
                p = run / f"epoch-{e:02d}" / model / track / "result.json"
                try:
                    reports[e] = json.loads(p.read_text(encoding="utf-8"))
                except Exception:
                    continue
            for e, rep in reports.items():
                st = rep.get("status")
                if st in ("complete", "failed", "stopped") and state["notified"].get(str(e)) != st:
                    msg = epoch_message(run_rel, e, epochs, rep)
                    notify(msg)
                    log("notified " + msg)
                    state["notified"][str(e)] = st
                    save()
            failed = any(r.get("status") in ("failed", "stopped") for r in reports.values())
            done = sum(1 for r in reports.values() if r.get("status") == "complete")
            if failed:
                log("failed; watcher stops")
                break
            if done >= epochs:
                if not state["finished_notified"]:
                    last = reports.get(epochs) or {}
                    msg = epoch_message(run_rel, epochs, epochs, last) + " — ALL EPOCHS DONE"
                    notify(msg)
                    log("notified finish: " + msg)
                    state["finished_notified"] = True
                    save()
                break
            if not args.no_restart and not alive(run_rel):
                pid = launch(run_rel, Path(r"C:\Temp") / (Path(run_rel).name + "_watcher_run.log"))
                state["relaunches"] += 1
                save()
                msg = f"{run_rel} process had exited ({done}/{epochs} epochs done); relaunched small_run.py run (pid {pid})."
                notify(msg)
                log(msg)
            if args.once:
                print(json.dumps({"epochs": epochs, "done": done, "reports": {k: v.get("status") for k, v in reports.items()},
                                  "state": state}))
                break
        except Exception:
            log(traceback.format_exc())
        time.sleep(args.interval)


if __name__ == "__main__":
    main()
