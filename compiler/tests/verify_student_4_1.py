#!/usr/bin/env python3
"""Verify the 6 self-authored Task 4.1 SysY2022 programs using gcc + sylib-mini.c."""
from pathlib import Path
import json
import os
import shlex
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
PKG = ROOT / "项目4-综合实验-v2.5" / "学生配套"
TEST_DIR = PKG / "testbench" / "testcases" / "student"
BUILD_DIR = ROOT / "compiler" / "build" / "ref_4_1"
BUILD_DIR.mkdir(parents=True, exist_ok=True)

CASES = [
    {"name": "my_01_gcd_rec", "exit": 6},
    {"name": "my_02_const_loop_ctrl", "exit": 0},
    {"name": "my_03_matrix_param", "exit": 0},
    {"name": "my_04_float_conv", "exit": 0},
    {"name": "my_05_short_circuit_scope", "exit": 0},
    {"name": "my_06_array_io_sort", "exit": 0},
]


def main() -> int:
    cc = shlex.split(os.environ.get("CC", "gcc"))
    results = []
    all_ok = True
    for case in CASES:
        name = case["name"]
        sy_path = TEST_DIR / f"{name}.sy"
        in_path = TEST_DIR / f"{name}.in"
        out_path = TEST_DIR / f"{name}.out"
        exe_path = BUILD_DIR / name

        compile_cmd = cc + [
            "-std=c11",
            "-O0",
            "-Wall",
            "-Wextra",
            "-Werror",
            "-include",
            str(PKG / "sylib.h"),
            "-x",
            "c",
            str(sy_path),
            str(PKG / "sylib-mini.c"),
            "-o",
            str(exe_path),
        ]
        comp = subprocess.run(compile_cmd, capture_output=True, text=True)
        if comp.returncode != 0:
            print(f"{name}: COMPILE FAIL\n{comp.stderr}")
            all_ok = False
            results.append({"name": name, "passed": False, "error": comp.stderr})
            continue

        run = subprocess.run(
            [str(exe_path)],
            input=in_path.read_bytes(),
            capture_output=True,
            timeout=5,
        )
        expected_out = out_path.read_bytes().replace(b"\r\n", b"\n")
        actual_out = run.stdout.replace(b"\r\n", b"\n")
        ok = (actual_out == expected_out) and (run.returncode == case["exit"])
        all_ok = all_ok and ok
        status = "PASS" if ok else "FAIL"
        print(
            f"{name}: {status} "
            f"(exit={run.returncode}, expected_exit={case['exit']}, "
            f"stdout={actual_out.decode()!r})"
        )
        results.append(
            {
                "name": name,
                "passed": ok,
                "expected_exit": case["exit"],
                "actual_exit": run.returncode,
                "expected_stdout": expected_out.decode(),
                "actual_stdout": actual_out.decode(),
            }
        )

    (BUILD_DIR / "student-4-1-check.json").write_text(
        json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
