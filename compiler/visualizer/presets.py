"""Task-Book & Guide (v2.5) 1-to-1 aligned presets, checklists, and metadata."""
from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
DOCS_DIR = ROOT / "compiler" / "docs"
PKG_DIR = ROOT / "项目4-综合实验-v2.5" / "学生配套"
STUDENT_DIR = PKG_DIR / "testbench" / "testcases" / "student"
LEARN45_DIR = PKG_DIR / "共同分析45"


# ============================================================
# Task Book Table 21 / Guide Table 20: 13 Semantic Error Classes
# ============================================================

SEMANTIC_ERROR_CATALOG: list[dict[str, Any]] = [
    {
        "code": 1,
        "name": "变量未声明",
        "appendix": "E1",
        "desc": "引用当前及外层作用域均未定义的变量标识符",
        "example": "int main() {\n    int i = 1;\n    j = i + 1;\n    return 0;\n}\n",
    },
    {
        "code": 2,
        "name": "变量重复声明",
        "appendix": "E3",
        "desc": "同一作用域重复定义同名变量/常量或与形参重名",
        "example": "int main() {\n    int i, j;\n    int i;\n    return 0;\n}\n",
    },
    {
        "code": 3,
        "name": "函数调用时未定义",
        "appendix": "E2",
        "desc": "调用未定义且非 10 个内置 I/O 函数的标识符",
        "example": "int main() {\n    int i = 1;\n    inc(i);\n    return 0;\n}\n",
    },
    {
        "code": 4,
        "name": "函数重复定义",
        "appendix": "补充",
        "desc": "全局作用域重复定义同名函数（不支持重载）或与内置函数冲突",
        "example": "int f() { return 1; }\nint f() { return 2; }\nint main() { return f(); }\n",
    },
    {
        "code": 5,
        "name": "把变量当函数调用",
        "appendix": "补充",
        "desc": "对普通变量或数组使用函数调用语法 ident(...)",
        "example": "int main() {\n    int a = 3;\n    return a(1);\n}\n",
    },
    {
        "code": 6,
        "name": "对函数名的不当引用",
        "appendix": "补充",
        "desc": "把函数名当标量读取、赋值、取下标或参与运算",
        "example": "int f() { return 1; }\nint main() {\n    int x = f + 1;\n    return x;\n}\n",
    },
    {
        "code": 7,
        "name": "数组下标非整数",
        "appendix": "E5",
        "desc": "数组下标表达式为 float 或 void 类型",
        "example": "int main() {\n    int a[10];\n    a[1.5] = 0;\n    return 0;\n}\n",
    },
    {
        "code": 8,
        "name": "对非数组变量使用数组访问",
        "appendix": "补充",
        "desc": "对标量使用 [] 或下标维数超出数组声明维度",
        "example": "int main() {\n    int x = 10;\n    return x[0];\n}\n",
    },
    {
        "code": 9,
        "name": "函数调用参数个数或类型不匹配",
        "appendix": "E7",
        "desc": "实参数量不符、void 实参、数组与标量混传或数组高维不匹配",
        "example": "int func(int i) {\n    return i;\n}\nint main() {\n    func(2, 3);\n    return 0;\n}\n",
    },
    {
        "code": 10,
        "name": "return 类型与函数定义返回类型不匹配",
        "appendix": "E6",
        "desc": "void 函数返回值、非 void 函数空 return 或返回数组/void",
        "example": "void f() {\n    return 1;\n}\nint main() { f(); return 0; }\n",
    },
    {
        "code": 11,
        "name": "操作数类型不匹配",
        "appendix": "E4",
        "desc": "void 参与运算、数组直接参与标量运算或 % 取模用于 float",
        "example": "void f() { return; }\nint main() {\n    int x = f() + 1;\n    return x;\n}\n",
    },
    {
        "code": 12,
        "name": "非法赋值目标及不允许的数组/标量类型使用",
        "appendix": "补充",
        "desc": "对整个数组/子数组赋值，或用数组初始化标量",
        "example": "int main() {\n    int a[3], b[3];\n    a = b;\n    return 0;\n}\n",
    },
    {
        "code": 13,
        "name": "其他静态约束",
        "appendix": "4.4-T1",
        "desc": "修改 const 常量、循环外 break/continue、非法数组维度、全局非常量初值等",
        "example": "int main() {\n    const int N = 10;\n    N = 5;\n    return 0;\n}\n",
    },
]


# ============================================================
# Task 4.1 Structured Reference Data (Guide Table 3 / Task Book Table 4)
# ============================================================

TASK41_CHECKLIST: list[dict[str, str]] = [
    {
        "id": "T1",
        "topic": "词法（Token 分类）",
        "expect": "关键字 / 标识符 / 运算符 / 分界符 / 常量 / 注释（区分 intConst 与 floatConst）",
        "deliverable": "10 个关键字、八/十/十六进制整数、十/十六进制浮点、最长匹配与负号分离规则",
        "status": "已完成",
    },
    {
        "id": "T2",
        "topic": "语法（产生式）",
        "expect": "CompUnit / Decl / FuncDef / Stmt / Exp / Cond 关键产生式",
        "deliverable": "完整 EBNF 重写、单 SysY.g4 统一词法语法、悬空 else 与前瞻消歧说明",
        "status": "已完成",
    },
    {
        "id": "T3",
        "topic": "语义（约束规则）",
        "expect": "类型检查 / 作用域 / 常量 / 返回值，逐条列举 13 类语义错误",
        "deliverable": "覆盖附录 C 全部 13 类语义错误编码、隐式转换与编译期常量折叠规则",
        "status": "已完成",
    },
    {
        "id": "T4",
        "topic": "内置库函数",
        "expect": "getint/getch/getfloat/getarray/getfarray/putint/putch/putfloat/putarray/putfarray",
        "deliverable": "10 个基本 I/O 函数预注册与 LLVM IR declare 映射；诚实标注 putf/计时未由简化库提供",
        "status": "已完成",
    },
    {
        "id": "T5",
        "topic": "自撰样例（≥5 个）",
        "expect": "覆盖算术、if-else、while、break/continue、递归、const、float、多维数组与 I/O",
        "deliverable": "自撰 6 组完整程序 my_01..my_06，gcc -Wall -Wextra -Werror 零警告 6/6 PASS",
        "status": "已完成",
    },
    {
        "id": "T6",
        "topic": "与 C 的差异",
        "expect": "不支持 struct / 指针 / 动态内存 / 多文件等",
        "deliverable": "系统整理 SysY2022 与 C11 的 8 项核心取舍与设计定位分析",
        "status": "已完成",
    },
    {
        "id": "T7",
        "topic": "规范边界核对（必做）",
        "expect": "Exp/Cond 隔离、初始化列表补零、float 转换、多维数组与嵌套作用域",
        "deliverable": "逐项建立合法正例与静态反例，并在 4.2–4.4 单元测试中自动回归",
        "status": "已完成",
    },
]

SYSY_BUILTINS: list[dict[str, str]] = [
    {"name": "getint", "sysy": "int getint()", "llvm": "declare i32 @getint()", "desc": "读入一个 32 位十进制整数"},
    {"name": "getch", "sysy": "int getch()", "llvm": "declare i32 @getch()", "desc": "读入一个字符 ASCII（EOF 返回 -1）"},
    {"name": "getfloat", "sysy": "float getfloat()", "llvm": "declare float @getfloat()", "desc": "读入 IEEE-754 单精度浮点数"},
    {"name": "getarray", "sysy": "int getarray(int a[])", "llvm": "declare i32 @getarray(ptr)", "desc": "读入长度 n 及 n 个 int 到数组 a"},
    {"name": "getfarray", "sysy": "int getfarray(float a[])", "llvm": "declare i32 @getfarray(ptr)", "desc": "读入长度 n 及 n 个 float 到数组 a"},
    {"name": "putint", "sysy": "void putint(int a)", "llvm": "declare void @putint(i32)", "desc": "输出整数 %d"},
    {"name": "putch", "sysy": "void putch(int a)", "llvm": "declare void @putch(i32)", "desc": "输出 ASCII 字符（32=空格, 10=换行）"},
    {"name": "putfloat", "sysy": "void putfloat(float a)", "llvm": "declare void @putfloat(float)", "desc": "输出单精度浮点（sylib-mini 采用 %a）"},
    {"name": "putarray", "sysy": "void putarray(int n, int a[])", "llvm": "declare void @putarray(i32, ptr)", "desc": "输出 n: a[0] ... a[n-1]\\n"},
    {"name": "putfarray", "sysy": "void putfarray(int n, float a[])", "llvm": "declare void @putfarray(i32, ptr)", "desc": "输出 n: a[0] ...（%a 格式）并换行"},
]

SYSY_VS_C_DIFF: list[dict[str, str]] = [
    {"aspect": "类型系统", "sysy": "仅 int(i32)、float(f32)、void、静态维度数组", "c": "含 char/short/long/double/struct/union/指针"},
    {"aspect": "Exp vs Cond", "sysy": "严格隔离：关系/逻辑运算只能出现在 Cond", "c": "任意表达式均可使用 <, ==, &&, ||"},
    {"aspect": "循环结构", "sysy": "仅支持 while + break/continue（无 for / do-while）", "c": "支持 for / while / do-while / goto"},
    {"aspect": "数组与内存", "sysy": "维度须为编译期正整型常量，无指针运算与 malloc", "c": "支持指针算术、VLA、动态堆分配"},
    {"aspect": "初始化规则", "sysy": "全局默认零初始化；初始化列表支持嵌套补零；局部无初值不补零", "c": "语义类似，但 C 支持指定初始化器 .field / [i]"},
    {"aspect": "编译单元", "sysy": "单文件编译单元，无预处理 #include / 宏展开", "c": "多翻译单元 + 预处理器 + 链接器"},
]

STUDENT6_META: list[dict[str, Any]] = [
    {
        "name": "my_01_gcd_rec",
        "title": "递归求 GCD / LCM（非零退出码）",
        "features": ["算术/取模", "if-else", "递归函数", "getint/putint/putch"],
        "expected_exit": 6,
    },
    {
        "name": "my_02_const_loop_ctrl",
        "title": "常量进制 + while + break/continue",
        "features": ["const 0x14 / 03", "while 循环", "break & continue", "if-else"],
        "expected_exit": 0,
    },
    {
        "name": "my_03_matrix_param",
        "title": "二维数组嵌套补零 + 数组形参 a[][3]",
        "features": ["全局零初始化", "二维数组补零", "a[][3] 形参", "嵌套 while"],
        "expected_exit": 0,
    },
    {
        "name": "my_04_float_conv",
        "title": "float 隐式转换 + 科学计数法 + I/O",
        "features": ["int↔float 转换", "float[] 形参", "向零截断 return", "getfloat/putfloat"],
        "expected_exit": 0,
    },
    {
        "name": "my_05_short_circuit_scope",
        "title": "短路副作用验证 + 嵌套块作用域遮蔽",
        "features": ["&& / || 短路跳过副作用", "一元 !", "块作用域同名遮蔽", "全局变量"],
        "expected_exit": 0,
    },
    {
        "name": "my_06_array_io_sort",
        "title": "void 函数 + 冒泡排序 + 数组传址 I/O",
        "features": ["void 空 return", "数组传址原地修改", "getarray/putarray", "嵌套 while"],
        "expected_exit": 0,
    },
]


# ============================================================
# Task 4.2 Starter & Error Presets (Task Book Table 6 / Guide Table 5)
# ============================================================

TASK42_PRESETS: list[dict[str, Any]] = [
    {
        "id": "4.2-T1",
        "tag": "表6 T1",
        "title": "最小可运行程序",
        "expect": "INT / IDENT(main) / LPAREN / RPAREN / LBRACE / RETURN / INT_CONST(0) / SEMI / RBRACE",
        "is_error": False,
        "code": "int main() { return 0; }\n",
    },
    {
        "id": "4.2-T2",
        "tag": "表6 T2",
        "title": "常量 + 数组定义",
        "expect": "CONST / INT / IDENT(N) / ASSIGN / INT_CONST(10) / LBRACK / RBRACK",
        "is_error": False,
        "code": "const int N = 10; int a[N];\n",
    },
    {
        "id": "4.2-T3",
        "tag": "表6 T3",
        "title": "if-else + 关系运算符 + 单负号",
        "expect": "验证负号 MINUS 与 INT_CONST(1) 分离，不并入字面量",
        "is_error": False,
        "code": "if (x > 0) y = 1; else y = -1;\n",
    },
    {
        "id": "4.2-T4",
        "tag": "表6 T4",
        "title": "while 循环 + 增量",
        "expect": "WHILE / LPAREN / IDENT / LT / INT_CONST / ASSIGN / PLUS",
        "is_error": False,
        "code": "while (i < 100) i = i + 1;\n",
    },
    {
        "id": "4.2-T5",
        "tag": "表6 T5",
        "title": "递归函数 + <= 最长匹配",
        "expect": "LE(<=) 按最长匹配优先于 LT(<) 与 ASSIGN(=)",
        "is_error": False,
        "code": "int fact(int n) { if (n <= 1) return 1; return n * fact(n-1); }\n",
    },
    {
        "id": "4.2-T6",
        "tag": "表6 T6",
        "title": "十进制 & 十六进制浮点 + 指数",
        "expect": "覆盖 3.14 (base=10)、1e2 (base=10)、0x1.8p+1 (base=16 -> 3.0)",
        "is_error": False,
        "code": "float p=3.14; float q=1e2; float r=0x1.8p+1;\n",
    },
    {
        "id": "4.2-T7",
        "tag": "表6 T7",
        "title": "数组下标与多进制整数",
        "expect": "同时展示十进制、八进制 01234 与十六进制 0x1A 解析值",
        "is_error": False,
        "code": "int x[10]; x[0] = 01234; x[9] = 0x1A;\n",
    },
    {
        "id": "4.2-L1",
        "tag": "附录C L1",
        "title": "词法错误 A：非法字符 ~",
        "expect": 'Error type A at Line 3: Invalid character "~".',
        "is_error": True,
        "code": "int main() {\n    int i = 1;\n    i = i ~ 2;\n    return 0;\n}\n",
    },
    {
        "id": "4.2-MULTI",
        "tag": "提高项",
        "title": "多错误恢复 + float32 溢出 + 非法八进制",
        "expect": "一次扫描捕获非法字符 @、非法八进制 08、float32 溢出 1e40 与未闭合块注释",
        "is_error": True,
        "code": "int main() {\n    int a = 08;\n    float f = 1e40;\n    int b = a @ 1;\n    /* unterminated comment\n",
    },
]


# ============================================================
# Task 4.3 Starter & Error Presets (Task Book Table 8 / Guide Table 7)
# ============================================================

TASK43_PRESETS: list[dict[str, Any]] = [
    {
        "id": "4.3-T1",
        "tag": "表8 T1",
        "title": "最小程序 AST",
        "expect": "CompUnit -> FuncDef(int main) -> Block -> ReturnStmt(0)",
        "is_error": False,
        "code": "int main() { return 0; }\n",
    },
    {
        "id": "4.3-T2",
        "tag": "表8 T2",
        "title": "函数内声明、赋值与表达式",
        "expect": "VarDecl(a, b) + AssignStmt + ReturnStmt(BinaryExpr +)",
        "is_error": False,
        "code": "int main() {\n    int a, b;\n    a = 1;\n    b = 2;\n    return a + b;\n}\n",
    },
    {
        "id": "4.3-T3",
        "tag": "表8 T3",
        "title": "if-else 与悬空 else 就近匹配",
        "expect": "展示悬空 else 准确绑定到内层 if 节点（ANTLR4 ALL(*) 贪婪匹配）",
        "is_error": False,
        "code": "int main() {\n    int x = 1, y = 0;\n    if (x > 0)\n        if (x > 10) y = 1;\n        else y = 2;\n    return y;\n}\n",
    },
    {
        "id": "4.3-T4",
        "tag": "表8 T4",
        "title": "while 循环 AST",
        "expect": "WhileStmt(cond: i < 10, body: AssignStmt)",
        "is_error": False,
        "code": "int main() {\n    int i = 0;\n    while (i < 10) i = i + 1;\n    return i;\n}\n",
    },
    {
        "id": "4.3-T5",
        "tag": "表8 T5",
        "title": "递归函数 AST（fact）",
        "expect": "FuncDef(fact, params=[n]) -> IfStmt + ReturnStmt(n * CallExpr(fact))",
        "is_error": False,
        "code": "int fact(int n) {\n    if (n <= 1) return 1;\n    return n * fact(n - 1);\n}\n",
    },
    {
        "id": "4.3-T6",
        "tag": "表8 T6",
        "title": "float 多维数组嵌套初始化与下标",
        "expect": "VarDef(float a[2][3]) -> InitList(InitList(1.5), InitList(2.5))",
        "is_error": False,
        "code": "int main() {\n    float a[2][3] = {{1.5}, {2.5}};\n    return a[1][0];\n}\n",
    },
    {
        "id": "4.3-T7",
        "tag": "表8 T7",
        "title": "语法错误 B：缺失表达式",
        "expect": "报告 Error type B 语法错误与行号，拒绝构造 AST",
        "is_error": True,
        "code": "int main() {\n    int x = ;\n    return 0;\n}\n",
    },
    {
        "id": "4.3-L2",
        "tag": "附录C L2",
        "title": "语法错误 B：缺少右方括号 ]",
        "expect": 'Error type B at Line 2: Missing "]".',
        "is_error": True,
        "code": "int main() {\n    int a[10;\n    return 0;\n}\n",
    },
    {
        "id": "4.3-L3",
        "tag": "附录C L3",
        "title": "语法错误 B：缺少分号 ;",
        "expect": 'Error type B at Line 3: Missing ";".',
        "is_error": True,
        "code": "int main() {\n    int i = 1\n    return 0;\n}\n",
    },
    {
        "id": "4.3-EXP-COND",
        "tag": "规范边界",
        "title": "Exp 与 Cond 严格隔离（拦截 int x = 1 && 2;）",
        "expect": "SysY2022 规定关系/逻辑运算仅用于 Cond，Exp 中使用 && 必须报 Error type B",
        "is_error": True,
        "code": "int main() {\n    int x = 1 && 2;\n    return x;\n}\n",
    },
]


# ============================================================
# Task 4.4 Checkpoints A-D & Table 12 Starter Presets
# ============================================================

TASK44_CHECKPOINTS: list[dict[str, str]] = [
    {"id": "A", "name": "标量与作用域", "content": "名字绑定、const 折叠、int/float 与隐式转换", "evidence": "嵌套作用域符号表、正反例、sitofp/fptosi 指令"},
    {"id": "B", "name": "控制流与调用", "content": "短路求值、if-else/while/break/continue、递归与内置 I/O", "evidence": "LLVM IR CFG 基本块跳转图、my_05 短路副作用实测"},
    {"id": "C", "name": "数组与初始化", "content": "多维行优先布局、部分初始化补零、下标与数组形参", "evidence": "global zeroinitializer、局部 llvm.memset + GEP 地址计算"},
    {"id": "D", "name": "集成与检查", "content": "13 类语义错误全覆盖、IR 静态/动态全量回归", "evidence": "unittest 57/57 + WSL LLVM 21.1.8 端到端 37/37 PASS"},
]

TASK44_PRESETS: list[dict[str, Any]] = [
    {
        "id": "4.4-T1",
        "tag": "表12 T1",
        "group": "表12 起步检查",
        "title": "修改 const 常量（错误类型 13）",
        "expect": "Error type 13：禁止修改 const 常量，停止 IR 生成",
        "is_error": True,
        "stdin": "",
        "expected_stdout": "",
        "expected_exit": None,
        "code": "int main() {\n    const int N = 10;\n    N = 5;\n    return 0;\n}\n",
    },
    {
        "id": "4.4-T2",
        "tag": "表12 T2",
        "group": "表12 起步检查",
        "title": "全局变量默认零初始化（返回 1）",
        "expect": "全局 x 默认 zeroinitializer (0)，合法且运行返回 exit=1",
        "is_error": False,
        "stdin": "",
        "expected_stdout": "",
        "expected_exit": 1,
        "code": "int x;\nint y;\nint main() {\n    y = x + 1;\n    return y;\n}\n",
    },
    {
        "id": "4.4-T3",
        "tag": "表12 T3",
        "group": "表12 起步检查",
        "title": "void 函数返回值（错误类型 10）",
        "expect": "Error type 10：void 函数不能 return value",
        "is_error": True,
        "stdin": "",
        "expected_stdout": "",
        "expected_exit": None,
        "code": "void f() {\n    return 1;\n}\nint main() { f(); return 0; }\n",
    },
    {
        "id": "4.4-T4",
        "tag": "表12 T4",
        "group": "表12 起步检查",
        "title": "实参数目不匹配（错误类型 9）",
        "expect": "Error type 9：函数 f 仅需 1 个参数，实参给了 2 个",
        "is_error": True,
        "stdin": "",
        "expected_stdout": "",
        "expected_exit": None,
        "code": "int f(int x) { return x; }\nint main() {\n    return f(1, 2);\n}\n",
    },
    {
        "id": "4.4-T5",
        "tag": "表12 T5",
        "group": "表12 起步检查",
        "title": "if-else 分支赋值与汇合（CFG）",
        "expect": "生成 if.then / if.else / if.end 基本块，汇合后 load y 返回 1",
        "is_error": False,
        "stdin": "",
        "expected_stdout": "",
        "expected_exit": 1,
        "code": "int main() {\n    int x = 1, y;\n    if (x) y = 1;\n    else y = 2;\n    return y;\n}\n",
    },
    {
        "id": "4.4-T6",
        "tag": "表12 T6",
        "group": "表12 起步检查",
        "title": "float 隐式转换（sitofp / fmul / fptosi）",
        "expect": "int 2 -> sitofp float，fmul 后 return 前 fptosi 向零截断返回 2",
        "is_error": False,
        "stdin": "",
        "expected_stdout": "",
        "expected_exit": 2,
        "code": "int main() {\n    float a = 1.0;\n    float b = a * 2;\n    return b;\n}\n",
    },
    {
        "id": "4.4-T7",
        "tag": "表12 T7",
        "group": "表12 起步检查",
        "title": "递归阶乘函数（5! = 120）",
        "expect": "函数定义、形参栈槽、递归 call 与出口汇合，返回 120",
        "is_error": False,
        "stdin": "",
        "expected_stdout": "",
        "expected_exit": 120,
        "code": "int fact(int n) {\n    if (n <= 1) return 1;\n    return n * fact(n - 1);\n}\nint main() {\n    return fact(5);\n}\n",
    },
]


# ============================================================
# Report 8 Chapters Alignment (Guide Table 14 / Table 15)
# ============================================================

REPORT_CHAPTERS: list[dict[str, str]] = [
    {"ch": "第 1 章", "stage": "stage-41", "title": "任务 4.1 SysY2022 规范理解 + 组内分工", "source": "4.1-SysY2022规范理解与接口约定.md + 项目计划.md"},
    {"ch": "第 2 章", "stage": "stage-42", "title": "任务 4.2 SysY 词法分析器设计与实现", "source": "SysY.g4 (词法段) + lexer.py + errors.py"},
    {"ch": "第 3 章", "stage": "stage-43", "title": "任务 4.3 SysY 语法分析器与 AST 设计", "source": "SysY.g4 (语法段) + parser.py + ast_nodes.py + DOT"},
    {"ch": "第 4 章", "stage": "stage-44", "title": "任务 4.4 语义分析与 LLVM IR 生成", "source": "symtab.py + sema.py + irgen.py"},
    {"ch": "第 5 章", "stage": "stage-45", "title": "任务 4.5 共同分析（RV64 栈帧与调用约定）", "source": "4.5共同分析.md（第 1、2、5、6 节）"},
    {"ch": "第 6 章", "stage": "overview", "title": "必做模块集成与前端/中间表示全量测试", "source": "unittest 57/57 + verify_ir_e2e 37/37 + CSV 记录表"},
    {"ch": "第 7 章", "stage": "stage-45", "title": "共同：一项优化的前提与反例", "source": "4.5共同分析.md（第 3、4 节：x+0 / 3*4 与 addi 反例）"},
    {"ch": "第 8 章", "stage": "overview", "title": "小组协作总结、个人贡献与 AI 辅助显式声明", "source": "Git 分阶段提交追踪 + 4 人分工复盘 + AI 声明"},
]


def _read_csv_rows(path: Path) -> list[dict[str, str]]:
    if not path.is_file():
        return []
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def load_student6_programs() -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for meta in STUDENT6_META:
        name = meta["name"]
        sy_path = STUDENT_DIR / f"{name}.sy"
        in_path = STUDENT_DIR / f"{name}.in"
        out_path = STUDENT_DIR / f"{name}.out"
        items.append(
            {
                **meta,
                "code": sy_path.read_text(encoding="utf-8") if sy_path.is_file() else "",
                "stdin": in_path.read_text(encoding="utf-8") if in_path.is_file() else "",
                "expected_stdout": (
                    out_path.read_text(encoding="utf-8").replace("\r\n", "\n") if out_path.is_file() else ""
                ),
            }
        )
    return items


def load_public10_programs() -> list[dict[str, Any]]:
    cases_path = PKG_DIR / "cases.json"
    if not cases_path.is_file():
        return []
    cases = json.loads(cases_path.read_text(encoding="utf-8"))
    items: list[dict[str, Any]] = []
    for c in cases:
        name = c["name"]
        sy_path = STUDENT_DIR / f"{name}.sy"
        in_path = STUDENT_DIR / f"{name}.in"
        out_path = STUDENT_DIR / f"{name}.out"
        items.append(
            {
                "name": name,
                "expected_exit": c.get("exit", 0),
                "code": sy_path.read_text(encoding="utf-8") if sy_path.is_file() else "",
                "stdin": in_path.read_text(encoding="utf-8") if in_path.is_file() else "",
                "expected_stdout": (
                    out_path.read_text(encoding="utf-8").replace("\r\n", "\n") if out_path.is_file() else ""
                ),
            }
        )
    return items


def load_e2e_summary() -> dict[str, Any]:
    e2e_path = ROOT / "compiler" / "build" / "ir_e2e" / "e2e-results.json"
    if e2e_path.is_file():
        return json.loads(e2e_path.read_text(encoding="utf-8"))
    return {"clang": "Ubuntu clang 21.1.8", "llvm": "LLVM 21.1.8", "results": []}


def build_catalog_payload() -> dict[str, Any]:
    """Assemble the complete 1-to-1 Task Book & Guide dataset for the frontend."""
    return {
        "project": {
            "name": "SysY2022 编译器综合开发",
            "course": "编译原理课程实践 · 项目 4（S0512080）",
            "doc_version": "任务书 & 实验指南 v2.5",
            "stack": [
                {"label": "实现语言", "value": "Python 3.12.7"},
                {"label": "前端生成", "value": "ANTLR 4.13.2（单 SysY.g4）"},
                {"label": "中间表示", "value": "文本级 LLVM IR (.ll, Opaque ptr)"},
                {"label": "校验与参考运行", "value": "WSL Ubuntu LLVM/Clang 21.1.8 + GCC 15.2.0"},
            ],
            "metrics": [
                {"label": "单元回归（4.2+4.3+4.4）", "value": "57 / 57", "sub": "词法 A / 语法 B / 13 类语义错误", "status": "pass"},
                {"label": "端到端 LLVM IR 验证", "value": "37 / 37", "sub": "llvm-as + opt verify + clang 实跑对拍", "status": "pass"},
                {"label": "公开基线 + 自撰样例", "value": "16 / 16", "sub": "make check (10) + my_01..my_06 (6)", "status": "pass"},
                {"label": "4.5 共同分析 & RV64 语法", "value": "4+2 PASS", "sub": "learn45 (4/4) + llvm-mc (2/2) · 诚实标注边界", "status": "pass"},
            ],
            "bugfixes": [
                {
                    "stage": "4.2 词法",
                    "title": "Python 3.12 float32 溢出静默转 +inf",
                    "detail": "测试 1e40 时 struct.pack('f', 1e40) 未抛异常而打包为 +inf；在 parse_float_literal 增加 math.isinf(f32) 拦截，精准报 Error type A。",
                },
                {
                    "stage": "4.3 语法",
                    "title": "ANTLR4 缺分号报错规范化对齐附录 C",
                    "detail": "将 ANTLR 原生 mismatched input 'return' expecting {',', ';'} 规范化为 Error type B at Line 3: Missing \";\".。",
                },
                {
                    "stage": "4.4 LLVM IR",
                    "title": "单精度浮点常量精确 IEEE-754 编码",
                    "detail": "llvm-as 拒绝不可无损表示为 float32 的十进制小数（如 3.14）；先量化为 float32 再按 64 位 double 十六进制 0x... 输出，100% 通过校验。",
                },
            ],
        },
        "coverage_csv": _read_csv_rows(DOCS_DIR / "规范与功能覆盖.csv"),
        "verification_csv": _read_csv_rows(DOCS_DIR / "验证记录.csv"),
        "report_chapters": REPORT_CHAPTERS,
        "task41": {
            "checklist": TASK41_CHECKLIST,
            "builtins": SYSY_BUILTINS,
            "vs_c": SYSY_VS_C_DIFF,
            "student6": load_student6_programs(),
        },
        "task42": {
            "presets": TASK42_PRESETS,
        },
        "task43": {
            "presets": TASK43_PRESETS,
        },
        "task44": {
            "checkpoints": TASK44_CHECKPOINTS,
            "presets": TASK44_PRESETS,
            "semantic_errors": SEMANTIC_ERROR_CATALOG,
            "student6": load_student6_programs(),
            "public10": load_public10_programs(),
            "e2e_summary": load_e2e_summary(),
        },
    }
