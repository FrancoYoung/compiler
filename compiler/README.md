# SysY2022 编译器综合开发工程（Python + ANTLR4 + LLVM IR）

本工程为编译原理课程实践《项目 4：编译器综合开发》的个人/小组实现仓库，严格依据 **SysY2022 语言定义 V1** 与课程任务书 v2.5 构建。

## 工具链与版本

| 组件 | 选型与版本 | 运行环境 | 用途 |
| :--- | :--- | :--- | :--- |
| 实现语言 | Python 3.12.7 | Windows | 编译器主体（AST、语义分析、LLVM IR 生成） |
| 前端工具 | ANTLR 4.13.2 (`antlr4-tools` + `antlr4-python3-runtime==4.13.2`) + OpenJDK 25.0.1 | Windows | 词法与语法分析器生成（单个 `SysY.g4` 同时支撑 4.2 & 4.3） |
| 中间表示 | 文本格式 LLVM IR (`.ll`) | 跨平台 | 任务 4.4 目标 IR（手写生成，不依赖 `llvmlite`） |
| 参考 C 工具链 | GCC 15.2.0 (`gcc -std=c11`) + `make` | WSL Ubuntu | 配套 `make check`、`make learn45` 与 4.1 自撰样例参考执行 |
| IR 校验与执行（4.4 使用） | Ubuntu Clang 21.1.8 / LLVM 21.1.8 (`llvm-as`, `opt`) | WSL Ubuntu | 验证 `.ll` 语法/类型合法性，并链接 `sylib-mini.c` 端到端运行 |

## 目录结构

```text
compiler/
├── README.md                    # 本说明文档
├── grammar/                     # ANTLR4 词法语法规则（任务 4.2 & 4.3）
├── src/                         # 编译器 Python 源码（任务 4.2 ~ 4.4）
│   └── generated/               # antlr4 自动生成的 Python 代码
├── tests/                       # 自动化测试与验证脚本
│   └── verify_student_4_1.py    # 4.1 自撰 6 组样例参考校验脚本
├── build/                       # 本地测试编译产物（可随时清理）
└── docs/                        # 过程记录与报告素材
    ├── 4.1-SysY2022规范理解与接口约定.md
    ├── 项目计划.md
    ├── 规范与功能覆盖.csv
    └── 验证记录.csv
```

## 当前阶段常用命令

```bash
# 1. 验证配套 10 组公开样例与 4.5 参考样例（WSL 中执行）
cd "/mnt/d/Application/compile/project4/项目4-综合实验-v2.5/学生配套"
make check
make learn45

# 2. 验证任务 4.1 自撰的 6 组 SysY2022 样例（WSL 中执行）
python3 /mnt/d/Application/compile/project4/compiler/tests/verify_student_4_1.py
```

```powershell
# 3. 验证 Windows 端 ANTLR4 4.13.2 工具可用
antlr4 -v 4.13.2
```
