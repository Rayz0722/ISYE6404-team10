# 项目进度：Polymarket vs. Kalshi（ISyE 6404 Team 10）

更新：2026-12-02 · 对照文件：`isye6404-team10 abstract.pdf`

研究对象：NBA 2025–26 常规赛 game-winner 合约，两个平台逐场配对，YES = 主队赢，在开赛前 24 h（主分析）和 1 h 取价。

---

## 1. 已经写好的代码

| 步骤 | 文件 | 做什么 |
|---|---|---|
| 00 | `scripts/00_check_apis.py` | 确认三个 API 能连上 |
| 01 | `scripts/01_fetch_markets.py` | 拉两个平台的赛季市场列表 → `data/interim/` |
| 02 | `scripts/02_match_games.py` + `src/pmk/matching.py` | 按（美国日期, 客队, 主队）配对，YES 统一成主队赢 → `games.csv` |
| 03 | `scripts/03_fetch_prices.py` + `src/pmk/prices.py` | 两个截止点的价格、新鲜度、排除原因 → `analysis_table.csv` |
| 04 | `scripts/04_pilot_report.py` | 30 场试点的 go / no-go 数字 |
| 05 | `scripts/05_analyze.py` + `src/pmk/analysis/` | 准确度、校准、时间三项分析 + 图表；新增 `--tag`，敏感性分析不会覆盖主结果 |
| 06 | `scripts/06_fetch_onchain_trades.py` + `src/pmk/onchain.py` | **新** Polymarket-v1 链上成交（Hugging Face），约 11 GB 边下边过滤，只留下我们的 1231 个市场 |
| 07 | `scripts/07_fetch_results.py` + `src/pmk/results.py` | **新** 独立比分（ESPN）和两个平台的结算逐场对照，延期赛自动找补赛 |
| 08 | `scripts/08_onchain_check.py` | **新** 链上成交价和 CLOB / Kalshi 价格对比；生成三张敏感性分析表 |
| 09 | `scripts/09_sensitivity_summary.py` | **新** 主分析和敏感性分析放在一张表里对比 |

- 测试：`tests/` 下 13 个合成数据测试，全部通过，不需要联网。
- 依赖：新增 `pyarrow`，用来读 parquet。
- `*.parquet` 和 `data/raw/polymarket_v1/` 已经加进 `.gitignore`：链上成交文件 112 MB，超过 GitHub 单文件 100 MB 的上限，需要时重跑 06 就能生成。

## 2. 数据

| 内容 | 数量 |
|---|---|
| Polymarket NBA moneyline 市场 | 1241 |
| Kalshi `KXNBAGAME` event | 1233（每个 event 有 2 个 market） |
| 配对成功的比赛 | **1231** |
| 进入主分析（24 h / 1 h） | **1220 / 1225** |
| 链上成交 | 946 万笔，覆盖全部 1231 个市场，赛季内每天都有，没有缺天 |
| ESPN 比分 | 赛季窗口内 1239 场常规赛 |

主分析的排除原因（两个截止点合计 15 行）：没有 Kalshi 价格 7 行；没有 Kalshi 价格且两边结算不一致 4 行；没有 Polymarket 价格 2 行；没有 Kalshi 价格且 Polymarket 价格过旧 1 行；Kalshi 价格过旧 1 行。

## 3. 试点阶段的决定（2026-11-16，写在 `src/pmk/config.py`）

- **价格口径 = 中间价（mid）**。原因：试点里 78% 的 Polymarket 价格落在半分位上，而且主客两队相加正好等于 1。第 4.1 节的链上核对进一步证实了这一点。
- **新鲜度上限**：24 h 截止点用 1 小时，1 h 截止点用 10 分钟。
- **等价边界 = 0.005 Brier**。推导：价格系统性差 1 分，Brier 大约变化 2 × 0.391 × 0.01 ≈ 0.008；0.005 约等于 2/3 分，比 Kalshi 的最小价位（1 分）还小。
- `SEED = 6404`，bootstrap 次数 B = 10,000，校准模拟次数 10,000，校准分组边界 0 / .2 / .4 / .6 / .8 / 1。

## 4. 结果

### 4.1 价格定义：链上成交 vs CLOB（`reports/tables/onchain_check_summary.json`）

| | 24 h | 1 h |
|---|---|---|
| 截止前有链上成交 / 在新鲜度上限内 | 1229 / 1210 | 1229 / 1226 |
| 最近一笔成交距截止点（中位数） | 3.2 分钟 | 0.3 分钟 |
| 落在半分位上的比例：CLOB / 链上成交 | 71% / 1% | 97% / 0% |
| 链上成交与 CLOB 完全相等 | 2% | 0% |
| \|链上成交 − CLOB\| 的中位数 | 0.005 | 0.005 |
| \|差\| ≤ 1 分 | 89% | 99% |
| 平均差 | −0.0000 | −0.0002 |

**结论：Polymarket CLOB `/prices-history` 给的是买卖中间价，不是成交价。** 差值分布有两个峰，分别在 ±0.005（`reports/figures/onchain_gap_hist.png`）：成交价落在买一或卖一上，CLOB 落在两者中间。平均差约为 0，说明没有系统偏差。

### 4.2 结算核对（`data/processed/results_check.csv`）

- Polymarket 和 ESPN 一致 **1231 / 1231**，Kalshi 一致 **1228 / 1228**（另有 3 场 Kalshi 没有结算结果）。没有一场冲突。
- 4 场在原定日期延期了：

| 比赛 | 补赛日期 | 处理 |
|---|---|---|
| MIA@CHI 01-08 | 01-29 | Kalshi 原市场没有结算；不在分析表里 |
| DAL@MIL 01-25 | 03-31 | 已排除（两边结算不一致） |
| DEN@MEM 01-25 | 03-18 | 已排除（两边结算不一致） |
| GSW@MIN 01-24 | 01-25 | **还在分析样本里**，见第 5 节 |

此前没配上的那 2 个 Kalshi event，就是 DAL@MIL 和 DEN@MEM 补赛时开的新市场。

### 4.3 主分析（PM CLOB mid vs Kalshi mid，`reports/tables/results.json`）

**准确度**（24 h，n = 1220）

| | 值 |
|---|---|
| 平均 Brier：Polymarket / Kalshi | 0.1980 / 0.1986 |
| 平均 D（PM − K） | −0.0006 |
| 95% CI | [−0.0012, −0.000006] |
| 90% CI | [−0.0011, −0.0001]，完全落在 ±0.005 内 |
| SD(D) | 0.0106 |
| 符号检验 | PM 更好 467 场 / K 更好 463 场 / 平局 290 场（24%），p = 0.92 |
| Wilcoxon | p = 0.105 |
| 结论 | **能测出来，但实际意义可以忽略** |

**校准**：Polymarket 的 T = 2.81，p = 0.72；Kalshi 的 T = 2.28，p = 0.81。两边都没有拒绝"校准良好"。reliability 项的配对差为 0.00013，95% CI [−0.00038, 0.00076]。

**24 h → 1 h**（n = 1218）：Polymarket 的 Brier 变化 −0.0038，95% CI [−0.0062, −0.0014]；Kalshi 变化 −0.0044，95% CI [−0.0067, −0.0019]。两边都显著变准。平台差的变化为 +0.0006，95% CI [−0.0001, 0.0012]，没有显著变化。

### 4.4 敏感性分析（`reports/tables/sensitivity_summary.csv`）

| 口径 | n | 平均 D | 90% CI | 结论 | 符号检验 p | 校准 p（PM / K） |
|---|---|---|---|---|---|---|
| **主分析**：PM CLOB vs K mid | 1220 | −0.0006 | [−0.0011, −0.0001] | 能测出来但可忽略 | 0.92 | 0.72 / 0.81 |
| PM CLOB vs K 成交价 | 1199 | −0.0001 | [−0.0009, 0.0007] | 等价 | <0.001 | 0.63 / 0.64 |
| PM 链上成交 vs K 成交价（abstract 原定口径） | 1184 | +0.0002 | [−0.0006, 0.0011] | 等价 | <0.001 | 0.43 / 0.55 |
| PM 链上成交 vs K mid | 1201 | −0.0001 | [−0.0007, 0.0004] | 等价 | 0.78 | 0.51 / 0.74 |

- **准确度和校准的结论在四种口径下都不变**。时间分析的结论也不变：两边都变准，平台差没有变化。
- **符号检验要小心解读**：只要用 Kalshi 成交价，它就显著，但原因不是 Kalshi 更准。Kalshi 的最后成交价比中间价系统性地高约 1 分（大多打在卖价上），所以它给主队的概率总是略高一点。结果是主队赢时 Kalshi 有约 85% 的场次胜出，客队赢时只有 16–19%。主队胜率约 55.6%，于是符号检验量到的其实是主队胜率，不是预测能力。平均 D 不受这个影响。这一点本身也是主分析用 mid 的理由之一。

### 4.5 图表（`reports/figures/`，PNG + PDF）

- 主分析：`reliability`、`paired_diff_hist`、`price_scatter`
- 敏感性分析：上面三张图各带 `_sens_ktrade` / `_sens_trade` / `_sens_pmtrade` 后缀的版本
- 价格定义：`onchain_gap_hist`

## 5. 还要做的

**数据和规则（主要是 Haowen）**
- [ ] **人工核对结算规则**：`games.csv` 里的 `rules_verified` 全部是 `False`，试点 30 场也一样。自动打的规则标记没有参考价值：Polymarket 每场都标了 `postpone,cancel,overtime`（模板文字），Kalshi 一场都没标。
- [ ] **GSW@MIN（2026-01-24）**：比赛推迟到 01-25，但截止点是按原定开赛时间（01-24 22:30 UTC）算的。这场还在主分析里，要决定是排除，还是按补赛时间重新取价。
- [ ] **复核 60 个没配上的 Polymarket 市场**（`data/processed/unmatched_polymarket.csv`）。其中有一些是补赛新开的市场，比如 `nba-gsw-min-2026-01-25`，还有 10 月底开赛日期按 UTC 记的、12 月中旬附近的几场。
- [ ] **比赛结果的数据源**：abstract 写的是 NBA 官方记录，但 stats.nba.com 和 cdn.nba.com 都拒绝脚本访问，现在用的是 ESPN。二选一：报告里注明换了来源；或者手动从 nba.com 核对几场有疑问的比赛。
- [ ] 用 nba.com 核实 `config.py` 里赛季的起止日期（2025-10-21 到 2026-04-12）。

**报告（全员）**
- [ ] 写报告正文。
- [ ] 方法部分说明价格口径和 abstract 不同：abstract 的主口径是 last trade，实际用 mid。用第 4.1 节的链上证据说明理由，把 abstract 原定的口径作为敏感性分析（第 4.4 节）。
- [ ] 说明比赛结果的来源（ESPN）和延期赛的处理方式。
- [ ] 讨论符号检验对系统性价格偏移敏感（第 4.4 节）。
- [ ] 等价边界的推导写进方法部分（第 3 节）。

**收尾**
- [x] 填上 `README.md` 分工表里的成员名（2026-12-02 已按 abstract 的分工填好；README 同时改写成了从安装到运行每一步的完整说明）。
- [ ] 提交代码和结果。截至本文件写成时，06–09 步的代码、结果和本文件都还没 commit。
- [ ] 确认不需要重跑 06 之后，删掉 `data/raw/polymarket_v1/parts/`（118 MB 的断点续传缓存）。

## 6. 复现

```bash
uv sync && uv run pytest
uv run python scripts/01_fetch_markets.py
uv run python scripts/02_match_games.py
uv run python scripts/03_fetch_prices.py
uv run python scripts/05_analyze.py
uv run python scripts/06_fetch_onchain_trades.py
uv run python scripts/07_fetch_results.py
uv run python scripts/08_onchain_check.py
for t in ktrade trade pmtrade; do uv run python scripts/05_analyze.py --table data/processed/analysis_table_sens_$t.csv --tag _sens_$t; done
uv run python scripts/09_sensitivity_summary.py
```

API 返回都缓存在 `data/raw/`，重跑时不会重新下载。
