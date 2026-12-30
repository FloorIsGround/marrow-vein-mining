#!/usr/bin/env python3
"""Check the standalone source and replay a community build from its two public layers."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
NOTICES = ("COPYING", "COPYING.LESSER.txt", "LICENSE", "LICENSE-UPSTREAM.txt", "NOTICE")
ORIGINAL_TEXTS = {
    "LICENSE-UPSTREAM.txt": "6b53fd7deceac89ac7f5dbd9f17ecf70ba42f49b33d76f860bc5f165578712ad",
    "COPYING": "8b1ba204bb69a0ade2bfcf65ef294a920f6bb361b317dba43c7ef29d96332b9b",
    "COPYING.LESSER.txt": "e3a994d82e644b03a792a930f574002658412f62407f5fee083f2555c5f23118",
}
EXPECTED = {"enchantment": ["veinmining:vein_mining"], "keybind": ["veinmining:activate"]}
CAPS = {"WorldRead", "WorldWrite", "Hud", "Input", "Net", "Assets"}
ID, VERSION, MINECRAFT = "vein-mining", "0.1.0", "26.4.1"


def require(ok, message):
    if not ok:
        raise SystemExit(message)


def capture(*args):
    return subprocess.check_output(args, text=True).strip()


def run(*args):
    subprocess.run(["marrow", *args], check=True)


def records(payload):
    return {t["name"]: t["ids"] for t in payload["tables"] if t["count"]}


def validate(info):
    m = info["manifest"]
    require(m["id"] == ID and m["version"] == VERSION and m["side"] == "Both"
            and m["mc"] == [MINECRAFT] and m["namespaces"] == ["veinmining"], "Unexpected manifest")
    require(set(re.findall(r"\.(\w+)", m["caps"])) == CAPS, "Review capabilities")
    require(len(info["content_mcnt"]) == 1, "Expected one data-only MCNT")
    table = info["content_mcnt"][0]
    require(table["valid_data_only"] and table["entry"] == "content.mcnt"
            and records(table) == EXPECTED, "Missing enchantment or keybind")


def unpack(source, output, layers):
    require(sorted(layer["kind"] for layer in layers) == ["assets", "code"], "Expected exactly two layers")
    dest = output / "unpacked"
    dest.mkdir()
    remaining = {p.relative_to(source).as_posix() for p in source.rglob("*") if p.is_file()}
    remaining.add("content.mcnt")
    for layer in layers:
        code = layer["kind"] == "code"
        filename = f"{ID}-{VERSION}.marrow" if code else f'{ID}-assets-{layer["blake3"][:8]}.zip'
        require(layer["file"] == filename and re.fullmatch("[0-9a-f]{64}", layer["blake3"]), "Invalid layer name")
        path = output / "layers" / filename
        require(path.stat().st_size == layer["size"] <= (64 if code else 128) * 1024**2, "Unexpected size")
        layer["sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
        if shutil.which("b3sum"):
            require(capture("b3sum", path).split()[0] == layer["blake3"], "BLAKE3 mismatch")
        with ZipFile(path) as archive:
            require(archive.testzip() is None and
                    len(archive.namelist()) == layer["entries"] <= (4096 if code else 65534), "Invalid ZIP")
            for name in archive.namelist():
                require(name in remaining, f"Extra or repeated entry {name}")
                remaining.remove(name)
                if code:
                    require(name in NOTICES or name == "content.mcnt" or name.endswith(".blood"), name)
                else:
                    require(name.startswith(("assets/", "data/")) and name.endswith(".json"), name)
                data = archive.read(name)
                if name != "content.mcnt":
                    require(data == (source / name).read_bytes(), f"Changed entry {name}")
                (dest / name).parent.mkdir(parents=True, exist_ok=True)
                (dest / name).write_bytes(data)
        if code:
            info = json.loads(capture("marrow", "inspect", path, "--content", "--json"))
            require(info["ok"] and info["blake3"] == layer["blake3"], "Invalid code identity")
            validate(info)
    require(not remaining, f"Missing entries {remaining}")
    return dest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="a new directory for this build")
    out = parser.parse_args().output.resolve()
    require(not (ROOT / "mod").is_symlink() and not out.is_relative_to(ROOT / "mod"),
            "Choose a fresh build directory outside the mod source")
    out.mkdir(parents=True, exist_ok=False)
    require(capture("marrow", "--version") == "marrow 0.3.26", "Use Marrow 0.3.26")
    require(capture("blood", "--version").startswith("blood 0.0.26 "), "Use Blood 0.0.26")
    source = out / "source"
    source.mkdir()
    for path in (ROOT / "mod").rglob("*"):
        rel = path.relative_to(ROOT / "mod")
        require(not path.is_symlink(), f"Symlink at {rel}")
        if not path.is_file() or rel.parts[0] == "tests":
            continue
        require(path.suffix in (".json", ".blood"), f"Review source file {rel}")
        (source / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, source / rel)
    for name in NOTICES:
        require(not (ROOT / name).is_symlink(), name)
        shutil.copyfile(ROOT / name, source / name)
    for name, expect in ORIGINAL_TEXTS.items():
        require(hashlib.sha256((source / name).read_bytes()).hexdigest() == expect, f"Changed legal text in {name}")
    for name in ("marrow.blood", "LICENSE", "NOTICE"):
        require("LGPL-3.0-or-later" in (source / name).read_text(), "License mismatch")
    run("check", source, "--blood", "--strict-wiring", "--sandbox", "--check-textures", "--check-animations")
    checked = json.loads(capture("marrow", "test", ROOT / "mod", "--json"))
    require(checked["ok"] and checked["picked"] == checked["passed"] > 0 and
            checked["skipped"] == checked["refused"] == 0, "Tests incomplete")
    result = json.loads(capture("marrow", "pack", source, "--no-shrink", "-o", out / "layers", "--json"))
    require(result["ok"] and result["exported_content_mcnt"] == ["content.mcnt"], "No exported MCNT")
    layers = result["layers"]
    dest = unpack(source, out, layers)
    native = out / (ID + ".clot")
    run("fuse", dest, "--mc", MINECRAFT, "--compile", "--release", "--no-export-content",
        "--check-sides", "--sandbox", "-o", native)
    replay = json.loads(capture("marrow", "inspect", native, "--content", "--json"))
    require(replay["ok"] and replay["digest_ok"] and replay["mod_count"] == 1
            and replay["mods"][0]["id"] == ID and replay["mods"][0]["version"] == VERSION
            and records(replay["content"]) == EXPECTED, "Layer rebuild changed definitions")
    summary = dict(id=ID, version=VERSION, tests=checked["passed"], layers=layers, records=EXPECTED)
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
