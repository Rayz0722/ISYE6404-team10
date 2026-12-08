# 项目进度：Polymarket vs. Kalshi（ISyE 6404 Team 10）

更新：2026-12-08 · 对照文件：`isye6404-team10 abstract.pdf`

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
| 09 | `scripts/09_sensitivity_summary.py` | 主分析和敏感性分析放在一张表里对比 |
| 10 | `scripts/10_supplementary.py` + `src/pmk/analysis/supplementary.py` | **新** 补充非参数分析（第 4.6 节）：描述统计、正态性、六种推断方法对照、秩相关、核回归校准曲线、分层比较、赛季趋势、McNemar |
| 11 | `scripts/11_fetch_extra_cutoffs.py` | **新** 探索性截止点 12 h / 6 h / 2 h 的价格 → `prices_extra.csv`、`analysis_table_lead.csv` |
| 12 | `scripts/12_lead_time.py` | **新** 五个截止点上的准确度和平台差距（第 4.7 节） |

- 测试：`tests/` 下 18 个合成数据测试，全部通过，不需要联网。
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

### 4.6 补充非参数分析（`reports/tables/supplementary.json`，2026-12-07）

对照教授给的两份样例报告后补的。都在主分析样本上做（24 h，mid vs mid，n = 1220），用独立的随机数流，**主分析的数字没有变**。

**(a) 数据概览**（`descriptive.csv`，图 `price_density`）

| 24 h 截止点 | Polymarket | Kalshi |
|---|---|---|
| 价格均值 / 中位数 | 0.548 / 0.555 | 0.551 / 0.565 |
| 价格范围 | 0.055 – 0.955 | 0.055 – 0.955 |
| \|PM − K\| 中位数 / 均值 / 最大 | 0.5 分 / 0.8 分 / 9.5 分 | |
| Kalshi 买卖价差中位数 | | 2 分（1 h 时为 1 分） |

主队胜率 55.3%。截止前 Polymarket 链上成交额中位数 1.4 万 USDC（范围 76 – 52 万）。

**(b) D 不服从正态分布**（图 `d_qq`）：Shapiro–Wilk W = 0.898，p < 10⁻²⁷；Anderson–Darling A² = 31.2；偏度 −1.06，超额峰度 10.0；24% 的值正好是 0。这是用非参数方法的依据。

**(c) 同一个问题（E[D] = 0？）的六种做法**（`mean_d_methods.csv`）

| 方法 | 检验的量 | p | 95% CI |
|---|---|---|---|
| 配对 t（参数方法，作对照） | 均值 | 0.048 | [−0.00119, −0.000004] |
| Bootstrap 百分位法 | 均值 | | [−0.00120, −0.00002] |
| Bootstrap BCa | 均值 | | [−0.00123, −0.00003] |
| 符号翻转置换检验 | 均值 | 0.051 | |
| Wilcoxon 符号秩 | 伪中位数（HL 估计 = 0） | 0.105 | |
| 符号检验 | 中位数 | 0.92 | |

- **"能测出来"这个结论很勉强**：针对均值的四种方法都落在 0.05 附近，置换检验是 0.051。稳的是"差异小到可以忽略"：所有区间都远在 ±0.005 以内。报告里建议写成"最多有一个极小的差异"，不要强调显著。
- **三类检验结论不同的原因**：它们检验的不是同一个量。D 的中位数是 0，均值是负的，分布左偏。
- **Kalshi 给主队的价格系统性偏高**：平均高 0.28 分；Kalshi 更高 600 场、Polymarket 更高 330 场、相等 290 场，符号检验 p < 10⁻¹⁸。于是客队赢时 Polymarket 更准（288 比 147），主队赢时 Kalshi 更准（324 比 190）。主分析的符号检验同样受这个影响，只是程度比成交价口径轻。

**(d) 秩相关**

| | Spearman | Kendall | p |
|---|---|---|---|
| PM 价格 vs K 价格 | 0.9986 | 0.976 | ≈ 0 |
| \|PM − K\| vs PM 成交额 | −0.067 | −0.049 | 0.018 |
| \|D\| vs PM 成交额 | −0.024 | −0.017 | 0.40 |
| K 价差 vs PM 成交额 | −0.104 | −0.076 | < 0.001 |

成交额大的比赛两边价格略微更接近，但准确度差距和成交额无关。
**不要用"\|PM − K\| vs Kalshi 价差"这一项**：Pearson 是 +0.31，Spearman 是 −0.14，符号相反。原因是最小价位：价差 1 分时 Kalshi 的 mid 落在半分位上，价差 2 分时落在整分位上，而 Polymarket 的 mid 多在半分位上，所以秩相关量到的是价位网格，不是流动性。

**(e) 核回归校准曲线**（图 `calibration_smooth`，`calibration_smooth.csv`）：Nadaraya–Watson，高斯核，带宽用留一交叉验证选，两边都是 0.05；2000 次 bootstrap 的逐点 95% 带。只在价格的中间 95%（0.13 – 0.89）上估计。两个平台的对角线在整个区间内都落在带内，最大偏离 0.039。和分组检验的结论一致。
热门方偏差：热门方实际胜率 69.2%，Polymarket 平均报价 68.9%，残差 0.003，95% CI [−0.023, 0.028]，没有发现热门-冷门偏差。

**(f) 分层比较**（`strata_month.csv`、`strata_strength.csv`，图 `gap_by_month`）

| Kruskal–Wallis | H | df | p |
|---|---|---|---|
| D 按月份 | 3.90 | 6 | 0.69 |
| D 按热门程度（4 档） | 0.18 | 3 | 0.98 |
| \|PM − K\| 按月份 | 53.4 | 6 | < 10⁻⁹ |
| \|PM − K\| 按热门程度 | 10.6 | 3 | 0.014 |

准确度差距在各月、各档都一样；价格差距不一样。按月份的两两 Mann–Whitney（Holm 校正）显示 10 月和 12 月以后各月都不同，11 月和 2、3 月不同。

**(g) 赛季内趋势**（`weekly.csv`，图 `gap_weekly_trend`，25 周，每周至少 10 场）

| 每周均值 | Theil–Sen 斜率（每周） | 95% CI | Mann–Kendall τ | p |
|---|---|---|---|---|
| \|PM − K\| | −0.022 分 | [−0.034, −0.008] 分 | −0.54 | < 0.001 |
| Kalshi 价差 | −0.039 分 | [−0.068, −0.013] 分 | −0.43 | 0.002 |
| D | ≈ 0 | 包含 0 | 0.05 | 0.76 |

**这是补充分析里最有内容的发现**：两个平台的价格差从 10 月的平均 1.5 分收窄到 3 月的 0.6 分，Kalshi 的价差同步收窄，但准确度差距全季没有变化。

**(h) McNemar**：1211 场里（9 场有一边正好是 0.5，没有倾向，已去掉）两个平台只在 11 场上看好不同的球队：Polymarket 独对 8 场，Kalshi 独对 3 场，精确 p = 0.23。猜对率 69.2% 对 68.8%。

### 4.7 更多截止点（探索性，`reports/tables/lead_time.{csv,json}`，图 `lead_time`，2026-12-08）

**这一节是看过主结果之后加的，报告里要标成探索性分析，不能和预先定好的 24 h 主分析并列。**

- 新增 12 h、6 h、2 h 三个截止点。12 h 和 6 h 重新请求了 API（约 7,400 次，新增缓存 91 MB）；2 h 直接从第 03 步为 1 h 截止点缓存的窗口里读。3 h 没有做：现有缓存只到开赛前 3 h 的边界，要另外请求。
- 新截止点的新鲜度上限统一用 10 分钟（`config.EXPLORATORY_STALENESS_S`）。各截止点入选场数：24 h 1220，12 h 1216，6 h 1227，2 h 1225，1 h 1225。24 h 和 1 h 的价格和入选情况与主分析表逐行一致。
- 下面只用五个截止点都入选的 **1207 场**，每场比赛是一个区组。

| 截止点 | Brier：PM | Brier：K | 平均 D | D 的 95% CI | 平均 \|PM − K\| | K 价差 |
|---|---|---|---|---|---|---|
| 24 h | 0.1989 | 0.1995 | −0.0006 | [−0.0012, −0.00002] | 0.81 分 | 1.98 分 |
| 12 h | 0.1972 | 0.1969 | +0.0002 | [−0.0001, 0.0006] | 0.53 分 | 1.16 分 |
| 6 h | 0.1960 | 0.1963 | −0.0004 | [−0.0008, 0.00001] | 0.49 分 | 1.11 分 |
| 2 h | 0.1955 | 0.1956 | −0.0000 | [−0.0004, 0.0003] | 0.43 分 | 1.09 分 |
| 1 h | 0.1950 | 0.1951 | −0.0000 | [−0.0004, 0.0003] | 0.45 分 | 1.07 分 |

| 跨截止点的检验 | Friedman χ²（df = 4） | p | Page 趋势检验（越临近越小）p |
|---|---|---|---|
| Brier，Polymarket | 67.6 | < 10⁻¹³ | < 10⁻¹⁰ |
| Brier，Kalshi | 78.7 | < 10⁻¹⁵ | < 10⁻¹³ |
| \|PM − K\| | 207.1 | < 10⁻⁴³ | < 10⁻³⁰ |
| Kalshi 价差 | 766.9 | < 10⁻¹⁶⁴ | < 10⁻⁵⁸ |
| D | 7.70 | 0.10 | 见下 |

- **两个平台都随着开赛临近单调变准**，1 h 比 24 h 的 Brier 低约 0.004（PM −0.0038，K −0.0044，配对 bootstrap 的 95% CI 都不含 0）。提升主要发生在 24 h → 12 h。
- **两边价格也越来越接近**：平均价格差从 0.81 分降到 0.45 分，降幅大部分在 24 h → 12 h；Kalshi 的价差同期从 2 分降到 1.1 分。
- **平台间的准确度差距在每个截止点都落在 ±0.005 以内**，Friedman 检验不显著（p = 0.10）。
- **24 h 的"能测出来"没有在其他截止点重现**：只有 24 h 的 95% CI 不含 0，12 h 的符号反过来，2 h 和 1 h 基本是 0。D 对"越临近越大（趋向 0）"的 Page 检验 p = 0.010。24 h 也正是 Kalshi 价差最宽的时候（2 分对 1.1 分），mid 本身更粗。这进一步支持把主结论写成"没有实际差别"，不要强调 24 h 的显著性。
- 五个截止点各算一个 CI，没有做多重比较校正，这也是只能当探索性结果的原因之一。
- 图 `lead_time` 第一幅画的是相对 24 h 的配对变化，不是 Brier 的水平值。场间差异（SD 约 0.18）远大于 0.004 的场内变化，画水平值会看不出趋势。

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
- [ ] 讨论符号检验对系统性价格偏移敏感（第 4.4 节和第 4.6(c) 节）。
- [ ] 主结论的措辞：第 4.6(c) 节显示"能测出来"很勉强，决定报告里怎么写。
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
uv run python scripts/10_supplementary.py
uv run python scripts/11_fetch_extra_cutoffs.py
uv run python scripts/12_lead_time.py
```

API 返回都缓存在 `data/raw/`，重跑时不会重新下载。
