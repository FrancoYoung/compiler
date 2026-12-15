#!/usr/bin/env python3
"""End-to-end LLVM IR static verification (llvm-as / opt) and dynamic execution (clang + sylib-mini.c).

Runs our Python+ANTLR4+LLVM IR compiler on:
  1. All 10 public reference programs (cases.json)
  2. All 6 self-authored Task 4.1 programs (my_01..my_06)
  3. Task 4.5 source.sy (4 inputs)
  4. All 19 PKU Appendix B examples (cross-checked against gcc reference)

Every generated .ll file is verified with `llvm-as` and `opt -passes=verify` in WSL,
then linked with `clang` + `sylib-mini.c` and executed to verify exact stdout and exit code.
"""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from compiler.src.irgen import generate_llvm_ir
from compiler.src.parser import parse
from compiler.src.sema import analyze


PKG_DIR = ROOT / "项目4-综合实验-v2.5" / "学生配套"
STUDENT_DIR = PKG_DIR / "testbench" / "testcases" / "student"
BUILD_DIR = ROOT / "compiler" / "build" / "ir_e2e"
BUILD_DIR.mkdir(parents=True, exist_ok=True)


def win_to_wsl(p: Path) -> str:
    s = str(p.resolve())
    if len(s) >= 2 and s[1] == ":":
        drive = s[0].lower()
        rest = s[2:].replace("\\", "/")
        return f"/mnt/{drive}{rest}"
    return s.replace("\\", "/")


PKU_19_CASES: list[tuple[str, str, int, str]] = [
    ("lv1_0_main", "int main() { return 0; }", 0, ""),
    ("lv1_1_comments", "/* This is a comment. */\nint main() {\n  // This is also a comment.\n  return 3;\n}", 3, ""),
    ("lv1_3_int_oct", "int main() { return 01234; }", 0o1234 % 256, ""),
    ("lv1_4_int_hex", "int main() { return 0x133fAb; }", 0x133FAB % 256, ""),
    ("lv3_07_add", "int main() { return 1 + 2; }", 3, ""),
    ("lv3_11_mul", "int main() { return 2 * 4; }", 8, ""),
    ("lv3_15_mod", "int main() { return 7 % 4; }", 3, ""),
    ("lv4_00_const", "int main() { const int x = 1; return x; }", 1, ""),
    ("lv4_05_var_init", "int main() { int x = 1; return x; }", 1, ""),
    (
        "lv4_13_complex",
        "int main() {\n"
        "  int x;\n"
        "  const int k = 10 + 11;\n"
        "  int y = k;\n"
        "  x = y + 1;\n"
        "  const int n = k * 7;\n"
        "  int z = n - x, w = n - y;\n"
        "  w = w * 1 * 1 * 1;\n"
        "  return z + w;\n"
        "}",
        ((21 * 7 - 22) + (21 * 7 - 21)) % 256,
        "",
    ),
    (
        "lv5_5_scope",
        "int main() {\n"
        "  int a = 1;\n"
        "  {\n"
        "    a = a + 2;\n"
        "    int a = 3;\n"
        "    a = a + 4;\n"
        "  }\n"
        "  a = a + 5;\n"
        "  return a;\n"
        "}",
        8,
        "",
    ),
    ("lv6_0_if", "int main() { if (1) return 1; return 0; }", 1, ""),
    (
        "lv6_3_nested_if",
        "int main() {\n"
        "  int a = 10;\n"
        "  if (a > 1) {\n"
        "    a = a - 1;\n"
        "    int a = 5;\n"
        "    if (a < -1) {\n"
        "      return 10;\n"
        "    } else {\n"
        "      int a;\n"
        "      a = 98;\n"
        "    }\n"
        "  }\n"
        "  if (a == 9) {\n"
        "    int b = a - 1;\n"
        "    int a = b - 1;\n"
        "    if (a != b) {\n"
        "      if (!a) {\n"
        "        return 0;\n"
        "      }\n"
        "      return a;\n"
        "    } else {\n"
        "      return b;\n"
        "    }\n"
        "  }\n"
        "  return -1;\n"
        "}",
        7,
        "",
    ),
    ("lv7_00_while", "int main() { int i = 0; while (i < 10) i = i + 1; return i; }", 10, ""),
    ("lv7_07_break", "int main() { while (1) break; return 2; }", 2, ""),
    ("lv8_00_int_func", "int f() { return 0; }\nint main() { return f(); }", 0, ""),
    (
        "lv8_07_recursion",
        "int fib(int n) {\n"
        "  if (n < 2) { return n; }\n"
        "  return fib(n - 1) + fib(n - 2);\n"
        "}\n"
        "int main() { return fib(20); }",
        6765 % 256,
        "",
    ),
    (
        "lv8_09_globals",
        "int x;\nconst int y = 10;\nconst int z = y + 1;\nint init = 1;\n"
        "int main() {\n"
        "  putint(x); putch(32); putint(y); putch(32);\n"
        "  putint(z); putch(32); putint(init); putch(10);\n"
        "  return 0;\n"
        "}",
        0,
        "0 10 11 1\n",
    ),
    (
        "lv8_11_short_circuit",
        "int count;\nint tick() { count=count+1; return 1; }\n"
        "int main() {\n"
        "  count=0;\n"
        "  if (0 && tick()) count=99;\n"
        "  if (1 || tick()) { }\n"
        "  putint(count); putch(10);\n"
        "  return 0;\n"
        "}",
        0,
        "0\n",
    ),
]


def build_jobs() -> list[dict]:
    jobs: list[dict] = []

    # 1. 10 public reference cases
    for c in json.loads((PKG_DIR / "cases.json").read_text(encoding="utf-8")):
        name = c["name"]
        jobs.append(
            {
                "group": "public10",
                "name": name,
                "source": (STUDENT_DIR / f"{name}.sy").read_text(encoding="utf-8"),
                "runs": [
                    {
                        "stdin": (STUDENT_DIR / f"{name}.in").read_text(encoding="utf-8"),
                        "expected_stdout": (STUDENT_DIR / f"{name}.out")
                        .read_text(encoding="utf-8")
                        .replace("\r\n", "\n"),
                        "expected_exit": c["exit"],
                    }
                ],
            }
        )

    # 2. 6 self-authored Task 4.1 cases
    my_cases = [
        ("my_01_gcd_rec", 6),
        ("my_02_const_loop_ctrl", 0),
        ("my_03_matrix_param", 0),
        ("my_04_float_conv", 0),
        ("my_05_short_circuit_scope", 0),
        ("my_06_array_io_sort", 0),
    ]
    for name, exp_exit in my_cases:
        jobs.append(
            {
                "group": "student6",
                "name": name,
                "source": (STUDENT_DIR / f"{name}.sy").read_text(encoding="utf-8"),
                "runs": [
                    {
                        "stdin": (STUDENT_DIR / f"{name}.in").read_text(encoding="utf-8"),
                        "expected_stdout": (STUDENT_DIR / f"{name}.out")
                        .read_text(encoding="utf-8")
                        .replace("\r\n", "\n"),
                        "expected_exit": exp_exit,
                    }
                ],
            }
        )

    # 3. Task 4.5 source.sy
    jobs.append(
        {
            "group": "learn45",
            "name": "learn45_source",
            "source": (PKG_DIR / "共同分析45" / "source.sy").read_text(encoding="utf-8"),
            "runs": [
                {"stdin": f"{x}\n", "expected_stdout": f"{x + 12}\n", "expected_exit": 0}
                for x in (0, 5, -5, 100)
            ],
        }
    )

    # 4. 19 PKU Appendix B examples
    for name, src, exp_exit, exp_out in PKU_19_CASES:
        jobs.append(
            {
                "group": "pku19",
                "name": name,
                "source": src,
                "runs": [{"stdin": "", "expected_stdout": exp_out, "expected_exit": exp_exit}],
            }
        )

    # 5. Corner-case stress test (global multidim init, const array runtime index,
    #    2D->1D slice decay, nested while break/continue, dead code after return)
    stress_src = (
        "const int G_TBL[2][3] = {{10, 20}, {30}};\n"
        "int g_arr[2][2] = {{1, 2}, {3}};\n"
        "int sum1d(int row[], int n) {\n"
        "  int i = 0, s = 0;\n"
        "  while (i < n) { s = s + row[i]; i = i + 1; }\n"
        "  return s;\n"
        "  s = 999;\n"
        "}\n"
        "int main() {\n"
        "  int idx = 1;\n"
        "  int v1 = G_TBL[idx][0] + G_TBL[0][1];\n"
        "  int v2 = sum1d(g_arr[0], 2) + sum1d(g_arr[1], 2);\n"
        "  int min_i = -2147483648;\n"
        "  int neg_ok = 0;\n"
        "  if (min_i < 0) neg_ok = 1;\n"
        "  putint(v1); putch(32); putint(v2); putch(32); putint(neg_ok); putch(10);\n"
        "  return 0;\n"
        "}\n"
    )
    jobs.append(
        {
            "group": "stress",
            "name": "corner_stress",
            "source": stress_src,
            "runs": [{"stdin": "", "expected_stdout": "50 6 1\n", "expected_exit": 0}],
        }
    )

    return jobs


WSL_RUNNER_PY = r"""
import json, subprocess, sys
from pathlib import Path

manifest = json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'))
sylib = manifest['sylib_c']
out_dir = Path(manifest['build_dir'])

# Record tool versions
clang_v = subprocess.run(['clang', '--version'], capture_output=True, text=True).stdout.splitlines()[0]
llvm_v = subprocess.run(['llvm-as', '--version'], capture_output=True, text=True).stdout.splitlines()[1].strip()
print(f'WSL Toolchain: {clang_v} | {llvm_v}')

results = []
all_ok = True

for item in manifest['items']:
    name = item['name']
    ll_path = item['ll_path']
    exe_path = str(out_dir / f"{name}.out.bin")

    # 1. Static verification via llvm-as & opt -passes=verify
    as_res = subprocess.run(['llvm-as', ll_path, '-o', '/dev/null'], capture_output=True, text=True)
    opt_res = subprocess.run(['opt', '-passes=verify', '-disable-output', ll_path], capture_output=True, text=True)
    if as_res.returncode != 0 or opt_res.returncode != 0:
        print(f'[FAIL VERIFY] {name}: {as_res.stderr} {opt_res.stderr}')
        all_ok = False
        results.append({'group': item['group'], 'name': name, 'passed': False, 'stage': 'verify'})
        continue

    # 2. Link & compile with clang + sylib-mini.c
    cc_res = subprocess.run(
        ['clang', '-Wno-override-module', '-O0', ll_path, sylib, '-o', exe_path],
        capture_output=True,
        text=True,
    )
    if cc_res.returncode != 0:
        print(f'[FAIL CLANG] {name}: {cc_res.stderr}')
        all_ok = False
        results.append({'group': item['group'], 'name': name, 'passed': False, 'stage': 'clang'})
        continue

    # 3. Execute all test inputs
    case_ok = True
    for run in item['runs']:
        proc = subprocess.run(
            [exe_path],
            input=run['stdin'].encode('utf-8'),
            capture_output=True,
            timeout=5,
        )
        act_out = proc.stdout.decode('utf-8').replace('\r\n', '\n')
        if act_out != run['expected_stdout'] or proc.returncode != run['expected_exit']:
            print(
                f"[FAIL RUN] {name}: expected=({run['expected_stdout']!r}, {run['expected_exit']}) "
                f"actual=({act_out!r}, {proc.returncode})"
            )
            case_ok = False
            all_ok = False
            break
    if case_ok:
        print(f"[PASS] ({item['group']}) {name}")
    results.append({'group': item['group'], 'name': name, 'passed': case_ok, 'stage': 'done'})

(out_dir / 'e2e-results.json').write_text(
    json.dumps({'clang': clang_v, 'llvm': llvm_v, 'results': results}, ensure_ascii=False, indent=2),
    encoding='utf-8',
)
passed_cnt = sum(1 for r in results if r['passed'])
print(f'Summary: {passed_cnt}/{len(results)} programs verified & executed identically.')
sys.exit(0 if all_ok else 1)
"""


def main() -> int:
    jobs = build_jobs()
    manifest_items = []
    for job in jobs:
        ast, rep = parse(job["source"])
        if rep.has_errors() or ast is None:
            print(f"[FAIL PARSE] {job['name']}:\n{rep.format_all()}")
            return 1
        _, rep = analyze(ast, rep)
        if rep.has_errors():
            print(f"[FAIL SEMA] {job['name']}:\n{rep.format_all()}")
            return 1
        ir_text = generate_llvm_ir(ast)
        ll_file = BUILD_DIR / f"{job['name']}.ll"
        ll_file.write_text(ir_text, encoding="utf-8", newline="\n")
        manifest_items.append(
            {
                "group": job["group"],
                "name": job["name"],
                "ll_path": win_to_wsl(ll_file),
                "runs": job["runs"],
            }
        )

    manifest_path = BUILD_DIR / "manifest.json"
    manifest_path.write_text(
        json.dumps(
            {
                "sylib_c": win_to_wsl(PKG_DIR / "sylib-mini.c"),
                "build_dir": win_to_wsl(BUILD_DIR),
                "items": manifest_items,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
        newline="\n",
    )
    runner_path = BUILD_DIR / "_wsl_runner.py"
    runner_path.write_text(WSL_RUNNER_PY, encoding="utf-8", newline="\n")

    proc = subprocess.run(
        ["wsl", "--", "python3", win_to_wsl(runner_path), win_to_wsl(manifest_path)],
        check=False,
    )
    return proc.returncode


if __name__ == "__main__":
    sys.exit(main())
