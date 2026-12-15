# compiler
编译原理课程小组实验（项目 4：SysY2022 编译器综合开发）

## 技术栈
- **语言**：Python 3.12
- **前端**：ANTLR 4.13.2（单 `.g4` 覆盖词法与语法）
- **中间表示**：文本格式 LLVM IR (`.ll`)
- **参考运行与校验**：WSL Ubuntu (`gcc` / `clang` / `llvm-as` + `sylib-mini.c`)

## 分阶段推进记录

| 阶段 | 任务 | 状态 | 核心文档 / 入口 |
| :--- | :--- | :---: | :--- |
| Step 0 | 环境配置与参考基线 | ✅ 完成 | [compiler/README.md](compiler/README.md) |
| Task 4.1 | SysY2022 规范理解、接口约定与 6 组自撰样例 | ✅ 完成 | [4.1 规范理解与接口约定](compiler/docs/4.1-SysY2022规范理解与接口约定.md) · [项目计划](compiler/docs/项目计划.md) |
| Task 4.2 | SysY 词法分析器（ANTLR4 + Error type A） | ✅ 完成 | [SysY.g4](compiler/grammar/SysY.g4) · [4.2 设计与测试](compiler/docs/4.2-词法分析器设计与测试.md) |
| Task 4.3 | SysY 语法分析器与 AST（ANTLR4 + Error type B + DOT 可视化） | ✅ 完成 | [ast_nodes.py](compiler/src/ast_nodes.py) · [4.3 设计与测试](compiler/docs/4.3-语法分析器与AST设计.md) |
| Task 4.4 | 语义分析（13 类错误）与 LLVM IR 生成 | ✅ 完成 | [sema.py](compiler/src/sema.py) · [irgen.py](compiler/src/irgen.py) · [4.4 设计与验证](compiler/docs/4.4-语义分析与LLVM_IR生成.md) |
| Task 4.5 | 目标代码与优化共同分析 + 8 章完整报告（4 人标准） | ✅ 完成 | [4.5 共同分析](compiler/docs/4.5共同分析.md) · [项目 4 综合实验报告](compiler/docs/项目4-综合实验报告.md) |

过程追踪表：[规范与功能覆盖.csv](compiler/docs/规范与功能覆盖.csv) | [验证记录.csv](compiler/docs/验证记录.csv)
