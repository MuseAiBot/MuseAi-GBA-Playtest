#!/usr/bin/env python3
"""Internal GBA playtest harness for Muse.

Purpose: Muse plays the patched output itself, from the exact game file
Git-FED supplied, before delivering a patch. No ROM is ever delivered,
uploaded, or committed. The patched output lives in a temp folder and is
deleted unless --keep-output is set for internal debugging.

The emulator core is mGBA (a real GBA emulator), driven headlessly:
Xvfb for display, scripted keys, and mGBA's built-in F12 core screenshot,
which writes the real 240x160 framebuffer even when the SDL viewport
renders black under Xvfb. Building a GBA core from scratch in Python
would be slower and less accurate than driving mGBA, so this harness is
the internal emulator layer: exact-file gate, patch, boot, keys,
screenshots, restart detection, proof report.

Usage:
  python3 -m muse_gba.playtest \
    --rom "Pokemon - Emerald Version (USA, Europe).gba" \
    --expect-sha1 f3ae088181bf583e55daf962a92bb46f4f1d07b7 \
    --patch Pokemon-Demoted-player-patch.bps \
    --steps examples/emerald-neighbor-house.json \
    --out proof/emerald-neighbor-house
"""
import argparse, hashlib, json, os, pathlib, shutil, subprocess, sys, tempfile, time
from .hashes import require_exact_game, crc32_hex, sha256_hex
from .patch import apply_patch, bps_info, PatchError

def png_nonblack(path):
    try:
        from PIL import Image
    except Exception:
        return None
    try:
        img = Image.open(path).convert("RGB")
        colors = img.getcolors(maxcolors=1000000)
        if not colors:
            return True
        total = sum(c for c, _ in colors)
        black = sum(c for c, rgb in colors if rgb == (0, 0, 0))
        return black < total * 0.98
    except Exception:
        return None

class Playtest:
    def __init__(self, emulator, out_dir):
        self.emulator = emulator
        self.out = pathlib.Path(out_dir).resolve()
        self.out.mkdir(parents=True, exist_ok=True)
        self.screens = self.out / "screens"
        self.screens.mkdir(exist_ok=True)
        self.shots = {}
        self.log = []
        self.proc = None
        self.xvfb = None
        self.display = None

    def note(self, msg):
        print(msg, flush=True)
        self.log.append(msg)

    def start(self, rom_path):
        exe = shutil.which(self.emulator) or (self.emulator if pathlib.Path(self.emulator).exists() else None)
        if not exe:
            raise RuntimeError(
                f"Emulator not found: {self.emulator}. Install mGBA or pass "
                "--emulator /path/to/mgba. Patch and hash proof can still run "
                "with --patch-only.")
        env = dict(os.environ)
        if not env.get("DISPLAY"):
            if not shutil.which("Xvfb"):
                raise RuntimeError("No DISPLAY and no Xvfb available for headless play")
            self.xvfb = subprocess.Popen(
                ["Xvfb", ":99", "-screen", "0", "1024x768x24"],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            env["DISPLAY"] = ":99"
            time.sleep(2)
        env.setdefault("SDL_RENDER_DRIVER", "software")
        env.setdefault("SDL_AUDIODRIVER", "dummy")
        env.setdefault("LIBGL_ALWAYS_SOFTWARE", "1")
        home_t = self.out / "home"; home_t.mkdir(exist_ok=True)
        env["HOME"] = str(home_t)
        log_file = open(self.out / "emulator.log", "wb")
        self.proc = subprocess.Popen(
            [exe, "--scale", "3", "-C", f"screenshotPath={self.screens}/",
             "-C", "logToStdout=1", str(rom_path)],
            env=env, stdout=log_file, stderr=subprocess.STDOUT, cwd=str(self.screens))
        self.note(f"emulator started pid={self.proc.pid} exe={exe}")
        self._connect_display(env["DISPLAY"])

    def _connect_display(self, display_name):
        try:
            from Xlib import X, display
        except Exception as e:
            raise RuntimeError(
                "python-xlib is required for scripted keys. "
                "Install it in a venv: pip install python-xlib Pillow") from e
        self.X = X
        self.d = display.Display(display_name)
        win = None
        for _ in range(60):
            if self.proc.poll() is not None:
                raise RuntimeError(f"Emulator exited during boot, code {self.proc.returncode}")
            time.sleep(0.5)
            cands = []
            for w in self.d.screen().root.query_tree().children:
                try:
                    g = w.get_geometry()
                except Exception:
                    continue
                if g.width >= 400 and g.height >= 300:
                    cands.append((g.width * g.height, w))
            if cands:
                cands.sort(reverse=True, key=lambda t: t[0])
                win = cands[0][1]
                break
        if win is None:
            raise RuntimeError("Emulator window never appeared")
        win.set_input_focus(X.RevertToParent, X.CurrentTime)
        self.d.sync()
        self.note("emulator window focused")

    def key(self, sym, hold=0.15, after=1.0):
        from Xlib import XK
        from Xlib.ext import xtest
        if self.proc.poll() is not None:
            raise RuntimeError(f"Emulator died before key {sym}, code {self.proc.returncode}")
        code = self.d.keysym_to_keycode(XK.string_to_keysym(sym))
        xtest.fake_input(self.d, self.X.KeyPress, code); self.d.sync(); time.sleep(hold)
        xtest.fake_input(self.d, self.X.KeyRelease, code); self.d.sync(); time.sleep(after)
        self.note(f"key {sym}")

    def shot(self, name):
        before = set(self.screens.glob("*.png"))
        self.key("F12", after=1.5)
        new = sorted(set(self.screens.glob("*.png")) - before)
        if len(new) != 1:
            raise RuntimeError(f"Screenshot {name}: expected 1 new PNG, got {len(new)}")
        dest = self.out / f"{name}.png"
        shutil.copyfile(new[0], dest)
        data = dest.read_bytes()
        info = {
            "file": dest.name,
            "bytes": len(data),
            "sha256": hashlib.sha256(data).hexdigest(),
            "nonblack": png_nonblack(dest),
        }
        self.shots[name] = info
        self.note(f"shot {name} bytes={info['bytes']} nonblack={info['nonblack']}")
        if info["nonblack"] is False:
            raise RuntimeError(f"Screenshot {name} is black, framebuffer proof failed")
        return info

    def run_steps(self, steps):
        for i, step in enumerate(steps):
            action = step.get("action")
            if action == "wait":
                time.sleep(float(step.get("seconds", 1)))
                self.note(f"wait {step.get('seconds', 1)}s")
            elif action == "key":
                for _ in range(int(step.get("repeat", 1))):
                    self.key(step["key"], float(step.get("hold", 0.15)),
                             float(step.get("after", 1.0)))
            elif action == "shot":
                self.shot(step["name"])
            elif action == "expect_alive":
                if self.proc.poll() is not None:
                    raise RuntimeError(f"Step {i}: emulator exited, code {self.proc.returncode}")
                self.note("expect_alive pass")
            elif action == "expect_not_same_as":
                name = step["name"]; other = step["other"]
                if name not in self.shots or other not in self.shots:
                    raise RuntimeError(f"Step {i}: missing shot {name} or {other}")
                if self.shots[name]["sha256"] == self.shots[other]["sha256"]:
                    raise RuntimeError(
                        f"Restart suspected: {name} is identical to {other}. "
                        "The game likely reset back to the earlier screen.")
                self.note(f"expect_not_same_as {name} != {other} pass")
            else:
                raise RuntimeError(f"Step {i}: unknown action {action!r}")

    def stop(self):
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=5)
            except Exception:
                self.proc.kill()
        if self.xvfb:
            self.xvfb.terminate()

def main(argv=None):
    ap = argparse.ArgumentParser(description="Muse internal GBA playtest harness")
    ap.add_argument("--rom", required=True, help="Exact game file Git-FED supplied")
    ap.add_argument("--expect-sha1", required=True, help="SHA1 of that exact file, Rule 1 gate")
    ap.add_argument("--patch", help="BPS or IPS patch to apply before playing")
    ap.add_argument("--steps", help="JSON list of wait/key/shot steps")
    ap.add_argument("--out", default="proof/playtest")
    ap.add_argument("--emulator", default=os.environ.get("MUSE_GBA_EMULATOR", "mgba"))
    ap.add_argument("--patch-only", action="store_true",
                    help="Verify exact file and patch only, do not launch emulator")
    ap.add_argument("--keep-output", action="store_true",
                    help="Internal debugging only, keep patched output in temp folder")
    args = ap.parse_args(argv)

    out = pathlib.Path(args.out); out.mkdir(parents=True, exist_ok=True)
    report = {"rule1_exact_game": None, "patch": None, "play": None, "result": "failed"}
    play = None
    tmp = tempfile.mkdtemp(prefix="muse-gba-")
    try:
        facts = require_exact_game(args.rom, args.expect_sha1)
        report["rule1_exact_game"] = facts
        print(f"Rule 1 pass: {facts['name']} sha1={facts['sha1']} crc32={facts['crc32']}")
        rom_data = pathlib.Path(args.rom).read_bytes()
        play_data = rom_data
        if args.patch:
            patch_data = pathlib.Path(args.patch).read_bytes()
            info = bps_info(patch_data) if patch_data[:4] == b"BPS1" else {}
            play_data, kind = apply_patch(rom_data, patch_data, args.patch)
            report["patch"] = {
                "name": pathlib.Path(args.patch).name, "type": kind,
                "patch_size": len(patch_data), **info,
                "output_size": len(play_data),
                "output_crc32": crc32_hex(play_data),
                "output_sha256": sha256_hex(play_data),
            }
            print(f"Patch pass: {kind} output crc32={report['patch']['output_crc32']} "
                  f"size={len(play_data)}")
        if args.patch_only:
            report["result"] = "patch-only-pass"
            return _finish(out, report, 0)
        if not args.steps:
            raise RuntimeError("--steps is required unless --patch-only")
        steps = json.loads(pathlib.Path(args.steps).read_text())
        play_rom = pathlib.Path(tmp) / "playtest-output.gba"
        play_rom.write_bytes(play_data)
        play = Playtest(args.emulator, out)
        play.start(play_rom)
        play.run_steps(steps)
        report["play"] = {"shots": play.shots, "log": play.log}
        report["result"] = "pass"
        return _finish(out, report, 0)
    except (PatchError, RuntimeError) as e:
        report["error"] = str(e)
        if play:
            report["play"] = {"shots": play.shots, "log": play.log}
        print(f"FAIL: {e}", file=sys.stderr)
        return _finish(out, report, 1)
    finally:
        if play:
            play.stop()
        if not args.keep_output:
            shutil.rmtree(tmp, ignore_errors=True)
        else:
            print(f"Internal output kept at {tmp}, never deliver this ROM")

def _finish(out, report, code):
    (out / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    lines = ["# Playtest proof report", "", f"Result: {report['result']}", ""]
    if report.get("rule1_exact_game"):
        f = report["rule1_exact_game"]
        lines += [f"Exact game: {f['name']}", f"SHA1: {f['sha1']}",
                  f"CRC32: {f['crc32']}", f"Size: {f['size']}", ""]
    if report.get("patch"):
        p = report["patch"]
        lines += [f"Patch: {p['name']} ({p['type']})",
                  f"Output CRC32: {p['output_crc32']}",
                  f"Output size: {p['output_size']}", ""]
    if report.get("play"):
        lines.append("Screenshots:")
        for name, s in report["play"]["shots"].items():
            lines.append(f"- {name}: {s['file']} {s['bytes']} bytes nonblack={s['nonblack']}")
        lines.append("")
    if report.get("error"):
        lines += [f"Error: {report['error']}", ""]
    (out / "REPORT.md").write_text("\n".join(lines))
    print(f"Report: {out / 'REPORT.md'}")
    return code

if __name__ == "__main__":
    raise SystemExit(main())
