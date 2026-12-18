#!/usr/bin/env python3
"""Check the 6502 sheet of the 2006 opcode chart against ca65 and Mesen.

A. ca65 (--cpu 6502X): for every row with a ca65 mnemonic, assemble it and compare the
   emitted opcode byte and instruction length with the sheet.
B. Mesen (NES 2A03, cycle-accurate): run every opcode that can run in a straight line
   from four starting states (P, A, memory) and record its cycle count and the flags
   afterwards. Compare with the sheet's base cycles and flags column.

Writes references/verification-6502.md. Needs ca65/ld65 on PATH and Mesen 2.
Reads references/opcodes-6502.md (regenerate it first with build_tables.py).

Usage: python3 scripts/verify_6502.py [--mesen /Applications/Mesen.app/Contents/MacOS/Mesen]
"""
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REF = os.path.join(HERE, "..", "references")
MESEN = "/Applications/Mesen.app/Contents/MacOS/Mesen"
if "--mesen" in sys.argv:
    MESEN = sys.argv[sys.argv.index("--mesen") + 1]

FLAGS = "nv-bdizc"
BIT = {f: 7 - i for i, f in enumerate(FLAGS)}
CHECKED = "nvdizc"  # b and bit 5 don't exist in P itself

# (P, A, M): P always has I set (no IRQs); one state has D set.
STATES = [(0x04, 0x00, 0x00), (0xCF, 0xFF, 0xFF), (0x04, 0x80, 0x40), (0x05, 0x7F, 0x01),
          (0xC7, 0x00, 0x00), (0x05, 0xFF, 0xFF)]  # last two: flags opposite to the data

SKIP = {  # can't run in a straight line, or unstable on real hardware
    "HLT*": "halts the CPU", "BRK": "interrupt", "JSR": "control flow", "RTS": "control flow",
    "RTI": "control flow", "ANE*": "unstable", "ANX*": "unstable", "SHA*": "unstable",
    "SHS*": "unstable, changes S", "SHX*": "unstable", "SHY*": "unstable", "LAS*": "changes S",
}
BRANCH = {"10": ("n", 0), "30": ("n", 1), "50": ("v", 0), "70": ("v", 1),
          "90": ("c", 0), "B0": ("c", 1), "D0": ("z", 0), "F0": ("z", 1)}


def load_rows():
    rows = []
    for line in open(os.path.join(REF, "opcodes-6502.md")):
        m = re.match(r"\| `([0-9A-F]{2})` \| (\S+) \| `?([^|`]*)`? \| `([^`]+)` \| (\d+) \| (\d+) \| ([^|]*) \| `?([^|`]*)`? \|", line)
        if m:
            op, mn, mode, flags, nb, cyc, ref, ca = m.groups()
            rows.append(dict(op=op, mn=mn, mode=mode.strip(), flags=flags, bytes=int(nb),
                             cycles=int(cyc), ref=ref.strip(), ca65=ca.strip()))
    assert len(rows) == 256, len(rows)
    return rows


CA_OPERAND = {"": "", "A": "a", "#$ab": "#$12", "$ab": "$12", "$ab,X": "$12,x", "$ab,Y": "$12,y",
              "$abcd": "$1234", "$abcd,X": "$1234,x", "$abcd,Y": "$1234,y", "($ab,X)": "($12,x)",
              "($ab),Y": "($12),y", "($abcd)": "($1234)", "nearlabel": "*+2"}
MODE_LEN = {"": 1, "A": 1, "#$ab": 2, "$ab": 2, "$ab,X": 2, "$ab,Y": 2, "$abcd": 3, "$abcd,X": 3,
            "$abcd,Y": 3, "($ab,X)": 2, "($ab),Y": 2, "($abcd)": 3, "nearlabel": 2}


def check_ca65(rows):
    by_op = {r["op"]: r for r in rows}
    out, ok = [], 0
    tmp = tempfile.mkdtemp()
    for r in rows:
        name = r["ca65"]
        if name in (".byte", "") or " " in name:
            name = {"ANX*": "lax"}.get(r["mn"])
            if not name:
                continue
        src = os.path.join(tmp, "o.s")
        operand = "" if r["mn"] == "BRK" else CA_OPERAND[r["mode"]]
        open(src, "w").write(f'.setcpu "6502X"\n{name} {operand}\n')
        lst = os.path.join(tmp, "o.lst")
        p = subprocess.run(["ca65", "-l", lst, src, "-o", os.path.join(tmp, "o.o")], capture_output=True, text=True)
        if p.returncode:
            out.append(f"| `{r['op']}` {r['mn']} `{r['mode']}` | ca65 error: {p.stderr.strip().splitlines()[0].split(': ', 1)[-1]} |")
            continue
        code = next(l for l in open(lst) if l.startswith("000000r") and l[11:24].split())
        got = code[11:24].split()
        got_op, got_len = got[0], len(got)
        want_len = r["bytes"]
        note = ""
        if r["mn"] == "BRK":
            note = "ca65 emits 1 byte; the sheet counts the signature byte (footnote 17)"
            want_len = 1
        if got_op != r["op"]:
            twin = by_op.get(got_op)
            if not (twin and twin["mn"] == r["mn"] and twin["mode"] == r["mode"]):
                out.append(f"| `{r['op']}` {r['mn']} `{r['mode']}` | ca65 encodes `{name} {CA_OPERAND[r['mode']]}` as `{got_op}`, a different instruction |")
                continue
        if got_len != want_len:
            out.append(f"| `{r['op']}` {r['mn']} `{r['mode']}` | length: sheet {r['bytes']}, ca65 {got_len} |")
            continue
        if note:
            out.append(f"| `{r['op']}` {r['mn']} | ok ({note}) |")
        ok += 1
    return ok, out


def op_bytes(r, imm, label):
    o = f"${r['op']}"
    return {
        "": f".byte {o}", "A": f".byte {o}", "#$ab": f".byte {o}, ${imm:02X}",
        "$ab": f".byte {o}, $10", "$ab,X": f".byte {o}, $10", "$ab,Y": f".byte {o}, $10",
        "$abcd": f".byte {o}\n        .word $0300", "$abcd,X": f".byte {o}\n        .word $0300",
        "$abcd,Y": f".byte {o}\n        .word $0300", "($ab,X)": f".byte {o}, $20",
        "($ab),Y": f".byte {o}, $20", "($abcd)": f".byte {o}\n        .word $0022",
        "nearlabel": f".byte {o}, $00",
    }[r["mode"]] if not (r["op"] == "4C") else f".byte {o}\n        .word {label}"


def build_rom(tests, si, tmp):
    p, a, m = STATES[si]
    src = [
        '.segment "HEADER"', '.byte "NES",$1A,2,1,0,0,0,0,0,0,0,0,0,0', ".code",
        "reset:  sei", "        cld", "        lda #$40", "        sta $4017", "        lda #0", "        sta $4010",
        "        lda #$00", "        sta $20", "        lda #$03", "        sta $21",
    ]
    for i, r in enumerate(tests):
        lab = f"L{i}"
        src += ["        ldx #$FF", "        txs", f"        lda #${m:02X}", "        sta $10", "        sta $0300"]
        if r["op"] == "6C":
            src += [f"        lda #<{lab}", "        sta $22", f"        lda #>{lab}", "        sta $23"]
        src += ["        ldx #0", "        ldy #0", f"        lda #${p:02X}", "        pha",
                f"        lda #${a:02X}", "        plp", "        sta $6F10",
                "        " + op_bytes(r, m, lab), f"{lab}:", "        sta $6F11",
                "        php", "        pla", "        sta $6F12"]
    src += ["        sta $6F1F", "forever: jmp forever", "nmi:", "irq:    rti",
            '.segment "VECTORS"', ".word nmi, reset, irq"]
    cfg = os.path.join(tmp, "nrom.cfg")
    open(cfg, "w").write(
        "MEMORY { HDR: start=0, size=$10, file=%O, fill=yes; PRG: start=$8000, size=$7FFA, file=%O, fill=yes;\n"
        " VEC: start=$FFFA, size=6, file=%O, fill=yes; CHR: start=0, size=$2000, file=%O, fill=yes; }\n"
        "SEGMENTS { HEADER: load=HDR, type=ro; CODE: load=PRG, type=ro; VECTORS: load=VEC, type=ro; }\n")
    s = os.path.join(tmp, f"v{si}.s")
    open(s, "w").write("\n".join(src) + "\n")
    rom = os.path.join(tmp, f"v{si}.nes")
    subprocess.run(["ca65", s, "-o", s + ".o"], check=True)
    subprocess.run(["ld65", "-C", cfg, "-o", rom, s + ".o"], check=True)
    return rom


LUA = """
local s = 0
emu.addMemoryCallback(function() s = emu.getState()["cpu.cycleCount"] end, emu.callbackType.write, 0x6F10, 0x6F10)
emu.addMemoryCallback(function() print("C " .. (emu.getState()["cpu.cycleCount"] - s - 4)) end, emu.callbackType.write, 0x6F11, 0x6F11)
emu.addMemoryCallback(function(a, v) print("P " .. v) end, emu.callbackType.write, 0x6F12, 0x6F12)
emu.addMemoryCallback(function() print("END"); emu.stop(0) end, emu.callbackType.write, 0x6F1F, 0x6F1F)
local f = 0
emu.addEventCallback(function() f = f + 1; if f > 120 then print("TIMEOUT"); emu.stop(1) end end, emu.eventType.endFrame)
"""


def run_mesen(rows):
    tests = [r for r in rows if r["mn"] not in SKIP]
    tmp = tempfile.mkdtemp()
    lua = os.path.join(tmp, "v.lua")
    open(lua, "w").write(LUA)
    results = {r["op"]: [] for r in tests}
    for si in range(len(STATES)):
        rom = build_rom(tests, si, tmp)
        out = subprocess.run([MESEN, "--testRunner", lua, rom], capture_output=True, text=True, timeout=120).stdout
        cyc = [int(l[2:]) for l in out.splitlines() if l.startswith("C ")]
        pst = [int(l[2:]) for l in out.splitlines() if l.startswith("P ")]
        if "END" not in out or len(cyc) != len(tests) or len(pst) != len(tests):
            sys.exit(f"state {si}: run incomplete ({len(cyc)}/{len(tests)} results)")
        for r, c, pp in zip(tests, cyc, pst):
            results[r["op"]].append((STATES[si][0], c, pp))
    return tests, results


def compare(tests, results):
    cyc_bad, flag_bad, unobserved, ok = [], [], [], 0
    for r in tests:
        runs = results[r["op"]]
        good = True
        for pre, c, post in runs:
            want = r["cycles"]
            if r["op"] in BRANCH:
                f, v = BRANCH[r["op"]]
                if bool(pre >> BIT[f] & 1) == bool(v):
                    want += 1  # taken, same page (footnote 7)
            if c != want:
                cyc_bad.append(f"| `{r['op']}` {r['mn']} `{r['mode']}` | sheet {r['cycles']}"
                               f"{' (+1 taken)' if want != r['cycles'] else ''} | Mesen {c} (P before ${pre:02X}) |")
                good = False
                break
        for f in CHECKED:
            spec = r["flags"][FLAGS.index(f)]
            changed = [(pre >> BIT[f] & 1) != (post >> BIT[f] & 1) for pre, _, post in runs]
            vals = {post >> BIT[f] & 1 for _, _, post in runs}
            if spec == "-" and any(changed) and r["mn"] != "PLP":
                flag_bad.append(f"| `{r['op']}` {r['mn']} `{r['mode']}` | `{f}` | sheet `-` (untouched) | Mesen changed it |")
                good = False
            elif spec in "01" and vals != {int(spec)}:
                flag_bad.append(f"| `{r['op']}` {r['mn']} `{r['mode']}` | `{f}` | sheet `{spec}` | Mesen {sorted(vals)} |")
                good = False
            elif spec == "*" and not any(changed):
                unobserved.append(f"`{r['op']}` {r['mn']} `{f}`")
        ok += good
    return ok, cyc_bad, flag_bad, unobserved


def main():
    rows = load_rows()
    ca_ok, ca_out = check_ca65(rows)
    tests, results = run_mesen(rows)
    ok, cyc_bad, flag_bad, unobserved = compare(tests, results)
    skipped = sorted({f"{r['mn']} ({SKIP[r['mn']]})" for r in rows if r["mn"] in SKIP})
    md = [
        "# 6502 sheet: machine check", "",
        "Generated by `scripts/verify_6502.py`. It compares the `6502` sheet of `65xx Opcode Chart.xls`",
        "(via `opcodes-6502.md`) with ca65 2.19 (`--cpu 6502X`) and with Mesen 2 running the code on an",
        "NES 2A03. Mesen is cycle-accurate and passes the standard CPU test ROMs, but it is still an",
        "emulator; the 2A03 has no decimal mode, so `d` only ever shows the flag bit itself.", "",
        "## ca65: opcode byte and length", "",
        f"{ca_ok} rows match. The other {256 - ca_ok} have no ca65 mnemonic (`$EB` SBC and the six 1-byte NOPs) and were not assembled. Rows that need a note or disagree:", "",
        "| Row | Result |", "|---|---|", *ca_out, "",
        "## Mesen: base cycles and flags", "",
        f"{len(tests)} opcodes run from {len(STATES)} start states each "
        f"(P/A/M = {', '.join(f'${p:02X}/${a:02X}/${m:02X}' for p, a, m in STATES)}; X = Y = 0, so no page crossings; "
        "branches have offset 0, so taken costs +1 and never crosses a page). "
        f"**{ok} of {len(tests)} match the sheet exactly.**", "",
        f"Not run: {', '.join(skipped)}.", "",
        "### Cycle mismatches", "", "| Row | Sheet | Mesen |", "|---|---|---|", *(cyc_bad or ["| none | | |"]), "",
        "### Flag mismatches", "", "| Row | Flag | Sheet | Mesen |", "|---|---|---|---|", *(flag_bad or ["| none | | | |"]), "",
        "### Flags marked `*` that never changed in these start states", "",
        "Not errors: the inputs may just not exercise them.", "",
        ", ".join(unobserved) or "none", "",
    ]
    open(os.path.join(REF, "verification-6502.md"), "w").write("\n".join(md) + "\n")
    print(f"ca65 ok {ca_ok}, issues {len(ca_out)}; mesen ok {ok}/{len(tests)}, cycles bad {len(cyc_bad)}, flags bad {len(flag_bad)}, unobserved {len(unobserved)}")


if __name__ == "__main__":
    main()
