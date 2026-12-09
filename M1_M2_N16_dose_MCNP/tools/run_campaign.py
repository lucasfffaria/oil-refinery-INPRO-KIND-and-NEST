#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
run_campaign.py -- driver of the MCNP6.3 campaign.  Called by RUN_ALL.bat.

Steps
  0) geometry tests (decks/geotest, VOID): no particle may be lost;
  1) for each case, IN ORDER OF PRIORITY (essential cases first):
       a) pilot run (small NPS) -> speed (histories/s) and relative error;
       b) production run: NPS chosen to bring the relative error at the
          decisive receptors (+y line at 100, 200, 300 and 500 m) to the
          target (--target-err, default 5 %), with a floor of --min-nps
          histories (default 2e7, the same as the cases already run) and a
          cap of --max-min minutes (default 60).  The cap uses the REAL
          speed measured in the cases already completed;
       c) updated post-processing (results/ always holds what has run).

Restartable: cases with DONE are skipped and pilots already run are
reused (runs/speeds.json).  An interrupted case (no DONE) is redone from
scratch.  Order: first the cases without a production run; then the
REFINEMENTS -- completed cases with fewer histories than the floor
(--min-nps), which are run again with more histories (same seed: the first
histories repeat and the result only improves).  The old result leaves
runs/prod only when the new one finishes (it goes to runs/_substituidos,
i.e. superseded).  --no-refine skips the refinements.
To redo a case, delete the folder runs/<stage>/<case> or use --redo.
On Windows, asks the system not to sleep while running.

Do NOT run two campaigns with the same cases at the same time: with the same
seed the histories are identical and the work is duplicated.  To share the
machine, split the cases (e.g. --only P_PST in one window, --only T_ in the
other).

Examples
  python tools/run_campaign.py --mcnp mcnp6 --tasks 20
  python tools/run_campaign.py --only P_PST --max-min 90        (PST only)
  python tools/run_campaign.py --only T_LP                      (LP turbine)
  python tools/run_campaign.py --essential-only                 (11 cases)
  python tools/run_campaign.py --post-only                      (results only)
"""
import argparse
import fnmatch
import json
import os
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUNS = ROOT / "runs"
LOG = RUNS / "campaign_log.txt"

NAME_STYLES = {
    "full": ["inp={c}.i", "outp={c}.o", "runtpe={c}.r", "mctal={c}.m"],
    "short": ["i={c}.i", "o={c}.o", "r={c}.r", "mc={c}.m"],
}

# Cases that answer the question of the paper; they run first.
ESSENTIAL = ["V1_open_point", "T_HP_Rv00", "T_HP_Rv60", "T_MSR_Rv00",
             "T_MSR_Rv60", "T_MSL_Rv60", "T_LP_roofL", "P_PST_Rp60_Wp60",
             "P_PST_Rp30_Wp60", "P_PST_Rp90_Wp120", "P_PST_Rp120_Wp120"]
# Receptors that decide the minimum distance (+y line, 1 m above ground)
KEY_LABELS = ["Y+0100", "Y+0200", "Y+0300", "Y+0500"]


def log(msg):
    RUNS.mkdir(exist_ok=True)
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{stamp}] {msg}"
    print(line, flush=True)
    with open(LOG, "a", encoding="utf-8") as fh:
        fh.write(line + "\n")


def keep_awake():
    """Asks Windows not to sleep while this process exists.
    Changes no system setting (and does not prevent a restart by
    Windows Update -- pause the updates during the campaign)."""
    if os.name != "nt":
        return False
    try:
        import ctypes
        es_continuous, es_system_required = 0x80000000, 0x00000001
        return bool(ctypes.windll.kernel32.SetThreadExecutionState(
            es_continuous | es_system_required))
    except Exception:
        return False


def slowdown_factor(speed, since=0.0):
    """Median of (pilot speed / real production speed) over the cases
    completed since 'since' (epoch).  Returns (factor, n_cases)."""
    ratios = []
    for done in sorted((RUNS / "prod").glob("*/DONE")):
        name = done.parent.name
        try:
            if done.stat().st_mtime < since:
                continue
        except OSError:
            continue
        try:
            kv = dict(t.split("=", 1) for t in done.read_text().split()
                      if "=" in t)
            nps, wall = float(kv["nps"]), float(kv["wall_s"])
        except (KeyError, ValueError, OSError):
            continue
        if name in speed and nps > 0 and wall > 0:
            ratios.append(speed[name] / (nps / wall))
    if not ratios:
        return 1.0, 0
    ratios.sort()
    k = len(ratios) // 2
    med = ratios[k] if len(ratios) % 2 else 0.5 * (ratios[k - 1] + ratios[k])
    return min(max(med, 0.8), 3.0), len(ratios)


def find_mcnp(user_value):
    cands = [user_value] if user_value else []
    cands += ["mcnp6", "mcnp6.exe",
              r"C:\mcnp6\mcnp-6.3.0-Windows\bin\mcnp6.exe",
              r"C:\MCNP630\Programa\mcnp-6.3.0-Windows\bin\mcnp6.exe",
              r"C:\MCNP630\Programa\mcnp-6.3.0-Windows\mcnp6.exe"]
    for c in cands:
        if not c:
            continue
        p = shutil.which(c)
        if p:
            return p
        if Path(c).is_file():
            return str(Path(c))
    return None


def mcnp_env():
    env = dict(os.environ)
    if not env.get("DATAPATH"):
        for d in (r"C:\MCNP630\Dados\MCNP_DATA",
                  r"C:\MCNP630\Dados\MCNP_DATA\MCNP_DATA"):
            if (Path(d) / "xsdir").is_file() or \
                    (Path(d) / "xsdir_mcnp6.3").is_file():
                env["DATAPATH"] = d
                log(f"DATAPATH not set; using {d}")
                break
    return env


def set_nps(text, nps):
    new, n = re.subn(r"(?im)^NPS\s+\S+", "NPS %d" % int(nps), text)
    if n != 1:
        raise RuntimeError("NPS card not found (or duplicated)")
    return new


def outp_status(outp_path):
    """Returns (ok, msg).  ok=False on a fatal error or lost particles."""
    if not outp_path.is_file():
        return False, "output file was not created"
    txt = outp_path.read_text(errors="replace").lower()
    if "fatal error" in txt:
        m = re.search(r"fatal error\.?([^\n]{0,160})", txt)
        return False, "FATAL: " + (m.group(1).strip() if m else "")
    if "bad trouble" in txt:
        return False, "BAD TROUBLE (see output)"
    lost = re.search(r"(\d+)\s+particles? got lost", txt)
    if lost and int(lost.group(1)) > 0:
        return False, f"{lost.group(1)} particles lost (geometry!)"
    if re.search(r"lost particle no\.", txt):
        return False, "lost particle (geometry!)"
    if "run terminated" not in txt:
        return False, "run did not terminate normally"
    return True, "ok"


def run_mcnp(mcnp, case, workdir, tasks, env, style):
    for ext in (".o", ".r", ".m", ".console.txt"):
        f = workdir / f"{case}{ext}"
        if f.exists():
            f.unlink()
    cmd = [mcnp] + [a.format(c=case) for a in NAME_STYLES[style]] + \
          ["tasks", str(tasks)]
    t0 = time.perf_counter()
    with open(workdir / f"{case}.console.txt", "w") as con:
        proc = subprocess.run(cmd, cwd=workdir, env=env, stdout=con,
                              stderr=subprocess.STDOUT)
    dt = time.perf_counter() - t0
    ok, msg = outp_status(workdir / f"{case}.o")
    return ok, msg, dt, proc.returncode


def prepare(stage, case, deck_text):
    wd = RUNS / stage / case
    wd.mkdir(parents=True, exist_ok=True)
    (wd / f"{case}.i").write_text(deck_text, newline="")
    return wd


def done_nps(case):
    """NPS of the completed production run (None if there is no DONE; inf if
    DONE does not give the NPS)."""
    f = RUNS / "prod" / case / "DONE"
    if not f.exists():
        return None
    try:
        kv = dict(t.split("=", 1) for t in f.read_text().split() if "=" in t)
        return float(kv["nps"])
    except (KeyError, ValueError, OSError):
        return float("inf")


def pilot_rel_error(case, meta, stage="pilot"):
    """Largest relative error of F5 at the decisive receptors, read from the
    MCTAL of the given stage.  None if not possible (no numpy, no file...)."""
    f = RUNS / stage / case / f"{case}.m"
    if not f.is_file():
        return None
    try:
        sys.path.insert(0, str(ROOT / "tools"))
        from mctal_reader import read_mctal, detector_results
        m = read_mctal(f)
        _, err, _, _ = detector_results(m, 5)
    except Exception:
        return None
    if case.startswith("V1"):
        idx = [2, 3, 4, 5]               # 100, 200, 300 and 500 m
    else:
        labels = [r["label"] for r in meta["receptors"]]
        idx = [labels.index(k) for k in KEY_LABELS if k in labels]
    errs = [float(err[i]) for i in idx if i < len(err)]
    errs = [e for e in errs if e > 0]
    return max(errs) if errs else None


def plan_nps(case, speed, a, meta, base_nps=None):
    """Production NPS: driven by the precision, with a time cap (max_min) and
    floors (min_nps / min_min; the floor overrides the cap).  speed =
    effective speed.  base_nps: in a refinement, the error comes from the
    existing production run (base_nps histories)."""
    if base_nps:
        re_p, n0, src = pilot_rel_error(case, meta, "prod"), base_nps, \
            "current production"
    else:
        re_p, n0, src = pilot_rel_error(case, meta), a.pilot_nps, "pilot"
    n_cap = speed * 60.0 * a.max_min
    if re_p:
        n = n0 * (re_p / a.target_err) ** 2 * a.safety
        why = (f"{src} error {100 * re_p:.1f} % -> target "
               f"{100 * a.target_err:.0f} %")
    else:
        n = speed * 60.0 * a.target_min
        why = f"no pilot error: target of {a.target_min:.0f} min"
    if n > n_cap:
        n = n_cap
        why += f"; cap of {a.max_min:.0f} min"
    if n < a.min_nps:
        n = a.min_nps
        why += f"; floor of {a.min_nps:.2g} histories"
    if n < speed * 60.0 * a.min_min:
        n = speed * 60.0 * a.min_min
        why += f"; floor of {a.min_min:.0f} min"
    return n, why


def postprocess_quiet():
    out = RUNS / "postprocess_log.txt"
    with open(out, "w") as fh:
        rc = subprocess.run([sys.executable,
                             str(ROOT / "tools" / "postprocess.py")],
                            cwd=ROOT, stdout=fh, stderr=subprocess.STDOUT
                            ).returncode
    return rc


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mcnp", default=os.environ.get("MCNP_EXE", ""))
    ap.add_argument("--tasks", type=int, default=20)
    ap.add_argument("--target-err", type=float, default=0.05,
                    help="target relative error at the decisive receptors")
    ap.add_argument("--max-min", type=float, default=60.0,
                    help="cap on the wall time per production case (min)")
    ap.add_argument("--min-min", type=float, default=5.0,
                    help="floor on the wall time per production case (min)")
    ap.add_argument("--target-min", type=float, default=15.0,
                    help="time per case when there is no pilot error (min)")
    ap.add_argument("--safety", type=float, default=1.3)
    ap.add_argument("--pilot-nps", type=float, default=2e6)
    ap.add_argument("--min-nps", type=float, default=2e7)
    ap.add_argument("--only", default="*", help="case filter (glob)")
    ap.add_argument("--essential-only", action="store_true")
    ap.add_argument("--skip-geotest", action="store_true")
    ap.add_argument("--redo", action="store_true")
    ap.add_argument("--no-refine", action="store_true",
                    help="do not rerun completed cases below the NPS floor")
    ap.add_argument("--post-only", action="store_true")
    ap.add_argument("--keep-runtpe", action="store_true")
    a = ap.parse_args()

    meta = json.loads((ROOT / "decks" / "case_list.json").read_text())
    RUNS.mkdir(exist_ok=True)
    try:
        import numpy  # noqa: F401
        import matplotlib  # noqa: F401
    except ImportError:
        log("WARNING: this Python has no numpy/matplotlib. MCNP runs "
            "normally, but the NPS is then driven by time only and the "
            "figures are made only after: "
            f'"{sys.executable}" -m pip install numpy matplotlib')

    if not a.post_only:
        mcnp = find_mcnp(a.mcnp)
        if not mcnp:
            log("ERROR: MCNP executable not found. Edit MCNP_EXE in "
                "RUN_ALL.bat (e.g. C:\\...\\bin\\mcnp6.exe).")
            sys.exit(2)
        env = mcnp_env()
        log(f"MCNP: {mcnp} | tasks {a.tasks} | target error "
            f"{100 * a.target_err:.0f} % | floor {a.min_nps:.2g} hist | "
            f"cap {a.max_min:.0f} min/case")
        if keep_awake():
            log("Windows: sleep blocked while the campaign runs "
                "(pause Windows Update to avoid an automatic restart)")
        style = "full"
        style_file = RUNS / "name_style.txt"
        if style_file.exists():
            style = style_file.read_text().strip() or "full"

        # ---------------- step 0: geometry
        if not a.skip_geotest:
            for g in meta["geotests"]:
                wd = RUNS / "geotest" / g
                if (wd / "DONE").exists() and not a.redo:
                    continue
                text = (ROOT / "decks" / "geotest" / f"{g}.i").read_text()
                wd = prepare("geotest", g, text)
                ok, msg, dt, rc = run_mcnp(mcnp, g, wd, a.tasks, env, style)
                if not ok and msg.startswith("output file") and \
                        style == "full":
                    log("output not created with 'inp=/outp='; trying 'i=/o='")
                    style = "short"
                    ok, msg, dt, rc = run_mcnp(mcnp, g, wd, a.tasks, env, style)
                style_file.write_text(style)
                log(f"GEOTEST {g}: {msg} ({dt:.0f} s)")
                if not ok:
                    log("STOPPING: fix the geometry/installation before "
                        f"going on. See {wd}")
                    sys.exit(3)
                (wd / "DONE").write_text("ok")

        # ---------------- selection and priority order
        cases = [c for c in meta["cases"]
                 if fnmatch.fnmatch(c["case"], a.only + "*")
                 or fnmatch.fnmatch(c["case"], a.only)]
        if a.essential_only:
            cases = [c for c in cases if c["case"] in ESSENTIAL]
        rank = {n: i for i, n in enumerate(ESSENTIAL)}
        cases.sort(key=lambda c: rank.get(c["case"], len(ESSENTIAL)))
        n_ess = sum(1 for c in cases if c["case"] in rank)
        log(f"{len(cases)} cases ({n_ess} essential first, then the "
            "sensitivity cases)")

        speed = {}
        sp_file = RUNS / "speeds.json"
        if sp_file.exists():
            speed = json.loads(sp_file.read_text())
        # The real speed is measured in this session only.
        t_session = time.time()
        slow, n_slow = 1.0, 0

        # mode: "novo" = new case, "refino" = refinement of a completed case
        jobs = []                  # (case, "novo" | "refino", current nps)
        for c in cases:
            nm = c["case"]
            if a.redo or done_nps(nm) is None:
                jobs.append((nm, "novo", None))
        if not a.no_refine and not a.redo:
            for c in cases:
                nm, dn = c["case"], done_nps(c["case"])
                if dn is not None and dn < a.min_nps * 0.999:
                    jobs.append((nm, "refino", dn))
        n_done = sum(1 for c in cases if done_nps(c["case"]) is not None)
        novos = [j[0] for j in jobs if j[1] == "novo"]
        refinos = [f"{j[0]} ({j[2]:.2g})" for j in jobs if j[1] == "refino"]
        log(f"{n_done} cases with production; without production: {len(novos)}"
            + (" (" + ", ".join(novos) + ")" if novos else ""))
        if refinos:
            log(f"refinements (below the floor of {a.min_nps:.2g} histories): "
                + ", ".join(refinos))

        def est_hours(jl):
            tot = 0.0
            for nm, mode, dn in jl:
                if nm in speed:
                    n, _ = plan_nps(nm, speed[nm] / slow, a, meta,
                                    dn if mode == "refino" else None)
                    tot += n / (speed[nm] / slow)
                else:                       # pilot + production at the floor
                    tot += 300.0 + a.min_nps / 8e3 * slow
            return tot / 3600.0

        if jobs:
            nj = [j for j in jobs if j[1] == "novo"]
            rj = [j for j in jobs if j[1] == "refino"]
            log(f"estimate: ~{est_hours(nj):.1f} h for the cases without "
                f"production + ~{est_hours(rj):.1f} h for the refinements "
                "(pilot speeds; corrected during the session)")
        for k, (name, mode, old_nps) in enumerate(jobs, 1):
            t_case = time.perf_counter()
            tag = "PRODUCTION" if mode == "novo" else "REFINEMENT"
            # ----- pilot
            if name not in speed or (a.redo and mode == "novo"):
                text = (ROOT / "decks" / "prod" / f"{name}.i").read_text()
                pw = prepare("pilot", name, set_nps(text, a.pilot_nps))
                ok, msg, dt, rc = run_mcnp(mcnp, name, pw, a.tasks, env, style)
                if not ok:
                    log(f"PILOT {name}: {msg}. Skipping this case.")
                    if not speed:
                        log("STOPPING: the first pilot failed, probably "
                            f"a problem common to all decks. See {pw}")
                        sys.exit(4)
                    continue
                speed[name] = a.pilot_nps / max(dt, 1.0)
                sp_file.write_text(json.dumps(speed, indent=1))
                log(f"PILOT {name}: ok, {dt:.0f} s, {speed[name]:.3g} hist/s")
                rt = pw / f"{name}.r"
                if rt.exists() and not a.keep_runtpe:
                    rt.unlink()
            # ----- production (or refinement in a separate folder)
            eff = speed[name] / slow
            nps, why = plan_nps(name, eff, a, meta,
                                old_nps if mode == "refino" else None)
            if mode == "refino" and nps <= old_nps * 1.01:
                log(f"REFINEMENT {name}: plan ({nps:.3g}) does not exceed the "
                    f"current run ({old_nps:.3g}); skipping")
                continue
            text = (ROOT / "decks" / "prod" / f"{name}.i").read_text()
            stage = "prod" if mode == "novo" else "prod_new"
            wd = prepare(stage, name, set_nps(text, nps))
            extra = f"; current {old_nps:.3g}" if mode == "refino" else ""
            log(f"{tag} {name} [{k}/{len(jobs)}]: NPS = {nps:.3g} ({why}"
                f"{extra}; ~{nps / eff / 60:.0f} min)")
            ok, msg, dt, rc = run_mcnp(mcnp, name, wd, a.tasks, env, style)
            log(f"{tag} {name}: {msg} ({dt / 60:.1f} min)")
            if ok:
                (wd / "DONE").write_text(f"nps={nps:.6g}\nwall_s={dt:.1f}\n")
                rt = wd / f"{name}.r"
                if rt.exists() and not a.keep_runtpe:
                    rt.unlink()
                if mode == "refino":
                    old = RUNS / "prod" / name
                    bak = RUNS / "_substituidos" / f"{name}__nps{old_nps:.3g}"
                    bak.parent.mkdir(exist_ok=True)
                    if bak.exists():
                        bak = bak.with_name(bak.name + f"_{int(time.time())}")
                    shutil.move(str(old), str(bak))
                    shutil.move(str(wd), str(old))
                    log(f"   previous result moved to {bak}")
                postprocess_quiet()
            slow, n_slow = slowdown_factor(speed, since=t_session)
            left = [j for j in jobs[k:]]
            if left:
                log(f"   case took {(time.perf_counter() - t_case) / 60:.0f} "
                    f"min; real speed = pilot / {slow:.2f}; remaining "
                    f"{len(left)}, ~{est_hours(left):.1f} h")

    # ---------------- final post-processing
    log("Post-processing ...")
    rc = postprocess_quiet()
    if rc != 0:
        log("Post-processing failed (needs numpy and matplotlib). See "
            "runs/postprocess_log.txt")
    else:
        log("Done. See the results/ folder (summary.md and figures/).")


if __name__ == "__main__":
    main()
