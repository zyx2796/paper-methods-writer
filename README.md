# 方法与实验章节写作 · Harbor 交付说明

题面：[查看官方题目](https://play.bohrium.com/challenge/product-arena-05-64faa4a2)。本目录是 Skill 源码，兼容 Harbor 的 `/app/submission/`；可直接从 [SKILL.md](SKILL.md) 查看入口、方法、依赖回退和适用范围。

1. 平台将本 Skill 安装到 `/skills/weekly-skill/`。在本地试用时，进入本目录，以 Python 3.10+ 按 [非赛例调用示例](examples/README.md) 运行；按需安装 [requirements.txt](requirements.txt) 中相应 Python 依赖。Harbor 运行优先用实际预装工具，根据 `environment/resources.yaml` 查可用资源。
2. 正式运行从 `/input/case.json`、实际 `task.md` 和原件取得本次任务；中间文件写到 `/app/work`。成品、证据定位、状态和不确定性写到 `/app/output`，其中 `result.json` 必须保留原 `case_id` 并满足当次 `output_contract`。启用编译或 Office 渲染时核验真实成品。未提供材料、原文未报告、证据冲突、工具失败分开记。
3. 本题验收：按实验或运行核对数据划分、参数、环境、指标与配置/日志，交可编辑章节和事实映射；冲突项保留双方位置，不把拟议实验写成已完成。 运行 `scripts/core.py check` 的用法见入口；按任务要求另核对主结果和实际产物。

`examples/` 仅供演示接口；正式输入、白板、结果和评测均由平台在运行时提供。本题题面未列 GitHub 加分项。

---

## 本地端到端复算记录（2026-12-03 实测，Python 3.13 / Windows，纯标准库）

| 组件 | 命令 | 实测结果 |
|---|---|---|
| `structured.py reconcile` | 对 `examples/input/facts.json`（r1 learning_rate config=0.01 vs log=0.005） | 与 `examples/output/conflicts.json` **逐字节一致**，`review_conflicts` 正确列出双观测及来源定位 |
| `core.py inventory` | 合成案例（case.json/config.yaml/train.log/README.md） | 4 文件清单含 bytes/ext |
| `core.py search` | `search input "learning_rate"` | 命中 config.yaml L1 精确行段 |
| `core.py quotes` | 2 条 `{file,start,end,quote}` 引文 | 双双 `verified=true, basis=source_lines` |
| `evidence.py index/search/verify` | BM25 索引 3 源 → 2 查询 → 1 论断台账 | `all_anchors_valid=true`，SHA256 与字面引文复核通过，`semantic_support=not_assessed` 如实标注 |
| `upstream/check_consistency.py` | 模板 manifest（含 [[TODO]]）→ 逐字段错误；填实 registry → `status: pass` | 占位符/缺字段/空 unit 均被拦截，填实后 0 error |
| `core.py check` | result.json + 2 个 artifact | `ok=true`，严格 JSON 校验并输出 SHA256 |

### 门禁拦截实测示例
- 同一 run 的 learning_rate 在 config 与 log 中取值不一致 → reconcile 产出 `review_conflicts`（不擅自取舍，交作者裁决）。
- registry 中 `value=null`、`sample_size=null`、`unit=""` → check_consistency 分别报 `INVALID_FACT_VALUE / INVALID_RESULT_SAMPLE_SIZE / MISSING_FACT_FIELD`。

> 注：本 Skill 以 `name: weekly-skill` 作为平台 harness 约定入口名（`/skills/weekly-skill`），原能力标识 `methods-repro` 见 git 历史。

---

## 附：v1.1.0 实测记录（2026-12-04）

1. **新增确定性骨架渲染器 `scripts/render.py`**：`render.py skeleton --facts facts.json --conflicts conflicts.json --out methods_skeleton.md` 从抽取的事实清单一键生成六节骨架——运行覆盖总表、带 `文件+定位` 锚点的参数来源表、冲突并列清单、复现清单（seed/环境/硬件/命令/数据集缺失项自动生成最短追问）、缺口清单、原始证据表。表格与清单行政工作全部离线完成，agent 预算集中用于章节写作。
2. **reconcile 畸形输入装甲**：facts 非列表/条目缺字段不再抛异常，降级为 `malformed_input` 诚实披露并继续可用。
3. **资源清单全量声明修复**：v1.0 的 `environment/resources.yaml` 仅声明 6/16 文件——README、GITHUB_URL、examples、`scripts/upstream/_common.py`（check_consistency.py 的导入依赖）会被平台 ingress 丢弃。已重写为 16/16 全量声明。
