#!/usr/bin/env python3
"""Check a Fleet or local gameplay run without printing private paths or host names."""

import argparse
import json
from pathlib import Path
import re
import struct


def require(ok, reason):
    if not ok:
        raise SystemExit(reason)


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def check_markers(log, markers):
    text = log.read_text(encoding="utf-8", errors="replace")
    for mark in markers:
        require(mark in text, "Missing assertion " + mark)
    require(not re.search(r"TRAP_|CMD_EXEC_FAIL|SVC_ERR_DENIED|QUARANTINED|VM_FAIL", text),
            "Inspect the failure in the game log")


def client(job, markers, log=None):
    report = read(job / "report.json")
    require(report["ok"] and len(report["scenarios"]) == 1, "Missing successful client report")
    s = report["scenarios"][0]
    n = s["total_steps"]
    require(s["aborted_at"] is None and s["failed"] == s["skipped"] == 0, "Incomplete client run")
    require(n == s["passed"] == len(s["results"]) > 0 and all(v["ok"] for v in s["results"]),
            "Missing or failing client steps")
    require(s["results"][-1]["kind"] == "strict_logs", "Missing strict log assertion")
    check_markers(log or job / "latest.log", markers)
    return dict(scenario=s["scenario"], steps=n)


def server(job, r, markers):
    require([stage["stage"] for stage in r["stages"]] == [1, 2], "Expected a real restart")
    for phase, stage in zip(["STAGE1", "RESTART"], r["stages"]):
        require(stage["ready"] and not stage["skipped"] and not stage["errors"]
                and stage["exit_code"] == 0 and stage["stop_mode"] == "clean", "Unclean server stop")
        stage_marks = [m for m in markers if m.startswith("VM_" + phase + "_")]
        require(len(stage_marks) == 3, "Missing persistence tests")
        check_markers(job / f"latest-stage{stage['stage']}.log", stage_marks)
    return dict(stages=2)


def multiplayer(job, r, markers, software):
    require(not r["server_vanilla"] and r["server"]["ready"] and r["server"]["exit_code"] == 0,
            "Dedicated modded server did not stop cleanly")
    check_markers(job / "server" / "latest.log", markers)
    names = set(r["clients"])
    if markers.intersection({"VM_REJOIN_OK", "VM_KEY_REJOIN_OK"}):
        require(names == {"Basalt", "Quarry"} and r["clients"]["Quarry"]["joins"] == 2,
                "Expected two miners and a reconnect")
    else:
        require(names == {"Quarry"}, "Missing gallery miner")
    steps = 0
    for name, c in r["clients"].items():
        require(c["ok"] and not c["errors"] and c["trap_count"] == 0 and c["exit_codes"]
                and not any(c["exit_codes"]), "Client trapped or exited abnormally")
        log = (job / "clients" / name / "latest.log").read_text(encoding="utf-8", errors="replace")
        for startup in log.split("Failed to create backend Vulkan")[1:]:
            require(software and "BackendCreationException: No Vulkan capable devices" in startup and
                    "Using graphics backend OpenGL" in startup,
                    "Unexpected renderer error or unsuccessful fallback")
        spec = read(job.parents[3] / (name + ".json"))
        require(c["steps_passed"] == c["steps_total"] == len(spec["steps"]) > 0, "Missing multiplayer steps")
        for shot in spec["expect_shots"]:
            require(re.fullmatch(r"[a-z]+[.]png", shot), "Unexpected screenshot name")
            with (job / "clients" / name / shot).open("rb") as stream:
                header = stream.read(24)
            require(header.startswith(b"\x89PNG\r\n\x1a\n") and struct.unpack(">II", header[16:24]) == (1920, 1080),
                    "Unexpected screenshot size")
        steps += c["steps_total"]
    return dict(players=len(names), steps=steps)


def verify(directory, local=False):
    args = read(directory / "invocation.json")
    hosts = args[args.index("--hosts") + 1].split(",")
    require(args[args.index("--marrow-runtime") + 1] == "0.3.26", "Unexpected runtime")
    kind = args[args.index("--kind") + 1]
    markers = set(re.findall(r"VM_[A-Z0-9_]+_OK", "\n".join(args)))
    require(markers, "Missing game assertions")
    if local:
        require(kind == "client", "Use Fleet for a dedicated server or multiplayer session")
        work = directory / "local"
        temp = work / "tmp"
        logs = list(temp.glob("**/logs/latest.log"))
        require(len(logs) == 1, "Expected one retained game log")
        expected = [args[i + 1] for i, value in enumerate(args) if value == "--expect-log"]
        summary = read(work / "result.json")
        require(summary["ok"] and not summary["dry_run"] and len(summary["rows"]) == 1
                and summary["rows"][0]["version"] == "26.4.1" and summary["rows"][0]["status"] == "pass", "Local game did not pass")
        report = client(work / "logs", expected, logs[0])
        scenario = read(directory / Path(args[args.index("--scenario") + 1]).name)
        require(summary["rows"][0]["scenario"] == report["scenario"] == scenario["id"],
                "Unexpected local scenario")
        return [dict(kind=kind, assertions=len(markers), **report)]
    jobs = list((directory / "results").glob("*/*/*/result.json"))
    require(sorted(path.parents[1].name for path in jobs) == sorted(hosts), "Incomplete host matrix")
    rows = []
    for path in sorted(jobs):
        r = read(path)
        require(r["kind"] == kind and r["ok"] and not r["errors"], "Fleet reported failure")
        if kind == "client":
            require(r["exit_code"] == 0, "Unclean client exit")
            details = client(path.parent, markers)
        elif kind == "server":
            details = server(path.parent, r, markers)
        elif kind == "multiplayer":
            software = "--render" in args and args[args.index("--render") + 1] == "software"
            details = multiplayer(path.parent, r, markers, software)
        else:
            raise SystemExit("Unrecognized job kind")
        rows.append(dict(kind=kind, os=r["os"], assertions=len(markers), **details))
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directories", type=Path, nargs="+")
    parser.add_argument("--local", action="store_true", help="Check one or more local mc-driver runs")
    options = parser.parse_args()
    print(json.dumps([row for d in options.directories for row in verify(d, options.local)], indent=2))
