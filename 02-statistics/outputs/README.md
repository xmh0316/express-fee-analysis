# outputs 目录说明

本目录由 `statistics.py` 自动生成，请勿手工修改数值类文件；每次重跑会覆盖对应文件，`run_log.txt` 为追加写入。

| 文件 | 生成时机 | 内容 |
| --- | --- | --- |
| `company_stats.csv` | 每次运行 | 公司记录数、占比、费用合计/均值/中位数/极值 |
| `monthly_stats.csv` | 每次运行 | 月度记录数、费用合计、均值、中位数、极值 |
| `amount_summary.csv` | 每次运行 | amount 均值、最大值、最小值、中位数、合计 |
| `cross_company_month.csv` | 每次运行 | 公司 × 月份交叉统计 |
| `cross_company_type.csv` | 每次运行 | 公司 × 类型交叉统计 |
| `供D调用的结构化数据.json` | 每次运行 | D 页面读取的唯一结构化入口，含口径与复核结论 |
| `复核记录.md` | 每次运行 | Python 双路径复核结果 + Excel 人工复核公式表 |
| `给C的待验证现象.md` | 每次运行 | 由真实统计结果生成的 ≥3 个待验证现象 |
| `清洗方案对比.md` / `.json` | 每次运行 | keep/drop 统计差异；drop 默认按 `is_outlier=1` 派生，`--compare-input` 仅在另有真实方案 CSV 时覆盖 |
| `stat_result.json` | 每次运行 | **正式交接文件**（keep 5853），供 D 逐项对账 |
| `stat_result_drop.json` | 每次运行 | drop 对照（5820），仅过程验证，不作成品展示 |
| `run_log.txt` | 每次运行追加 | 时间、输入相对路径、SHA-256、输入/筛选后行数、未归月行数、金额缺失行数、筛选条件、复核结论 |

> 本目录结果由 A 仓库正式表 `01-cleaning/results/cleaned.csv` 真实运行生成（keep 5853 行 / 136506.70 元，双路径复核 5/5 通过）。
> 按组长 Issue #4 定稿：最终产品统一用 5853 keep，33 条 350 元保留并标记，drop 只作过程验证。
> 任务书禁止预设统计数值、补造过程证据，因此所有数字均来自实际运行，Excel 人工复核栏仍由本人填写。
> 本目录全部文件不含本机绝对路径与用户名，`meta.input_csv` 为相对 `02-statistics/` 的路径。
