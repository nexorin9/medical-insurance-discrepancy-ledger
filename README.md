# 医保差异归因台账工具

对接HIS结算明细和医保平台回盘数据，用确定性规则引擎做差异金额归因，直接输出「差异台账表」（金额、分类、原因、科室），支持CLI查询和Excel导出。

## 项目背景

医院医保办在每月对账时，常常面临HIS结算数据与医保平台回盘数据不一致的问题。差异可能来源于：
- 项目对照差异
- 数量差异
- 单价差异
- 超出支付范围
- 重复计费
- 政策调整差异

传统方式需要人工逐条比对，耗时耗力。本工具通过确定性规则引擎自动归因，输出标准台账表，便于科室整改和申诉。

## 核心功能

- **数据加载**：支持从CSV/Excel/JSON文件加载HIS结算数据和医保回盘数据
- **差异归因**：六种差异类型自动分类，明确归因原因
- **台账生成**：输出标准格式台账表，支持Excel格式化
- **CLI查询**：支持按科室、差异类型、金额范围查询
- **汇总统计**：按科室、按类型统计差异汇总

## 快速开始

### 安装依赖

```bash
pip install -r requirements.txt
```

### 使用示例

```bash
# 分析差异并生成台账
python main.py analyze --his data/sample_his.csv --insurance data/sample_insurance.json --output output/ledger.csv

# 查看汇总统计
python main.py summary --input output/ledger.csv

# 查询特定科室差异
python main.py query --input output/ledger.csv --department 内科
```

## 项目结构

```
medical-insurance-discrepancy-ledger/
├── data/                   # 示例数据
├── templates/              # 模板文件
├── output/                  # 输出目录
├── src/
│   └── medical_insurance_discrepancy/
│       ├── models.py        # 数据模型
│       ├── his_loader.py    # HIS数据加载器
│       ├── insurance_loader.py  # 医保数据加载器
│       ├── attribution_engine.py # 差异归因引擎
│       ├── ledger_generator.py  # 台账生成器
│       ├── excel_formatter.py   # Excel格式化
│       └── cli.py           # CLI接口
├── main.py                 # CLI入口
├── run.py                  # 便捷运行脚本
├── requirements.txt        # 依赖清单
└── config.yaml             # 配置文件
```

## 差异类型说明

| 类型 | 说明 |
|------|------|
| 项目对照差异 | HIS项目代码/名称与医保返回不一致 |
| 数量差异 | 同一项目数量不一致 |
| 单价差异 | 同一项目单价不一致 |
| 超出支付范围 | 项目不在医保目录内 |
| 重复计费 | 同一费用在相近时间点重复出现 |
| 政策调整差异 | DRG权重变化等 |

## 配置文件说明

在 `config.yaml` 中可配置：
- 字段映射关系
- 差异分类阈值
- 科室列表

## 命令详解

### analyze — 差异归因分析

```bash
python main.py analyze --his <HIS数据文件> --insurance <医保数据文件> [选项]
```

**必填参数：**
- `--his`：HIS结算数据文件路径（支持 CSV/Excel/JSON）
- `--insurance`：医保回盘数据文件路径（支持 CSV/Excel/JSON）

**可选参数：**
- `--output`：输出台账文件路径（默认 `output/ledger.csv`）
- `--format`：输出格式 `csv` 或 `excel`（默认 `csv`）
- `--department`：按科室筛选（可选）
- `--type`：按差异类型筛选（可选）
- `--error-report`：生成错误报告文件路径（可选）

**示例：**
```bash
# 基本用法
python main.py analyze --his data/sample_his.csv --insurance data/sample_insurance.json

# 输出Excel格式，按内科筛选
python main.py analyze --his data/sample_his.csv --insurance data/sample_insurance.json --format excel --department 内科

# 生成错误报告
python main.py analyze --his data/sample_his.csv --insurance data/sample_insurance.json --error-report output/errors.csv
```

### summary — 汇总统计

```bash
python main.py summary --input <台账文件> [选项]
```

**必填参数：**
- `--input`：已生成的台账文件路径

**可选参数：**
- `--by-department`：按科室统计
- `--by-type`：按差异类型统计

**示例：**
```bash
# 查看全部汇总
python main.py summary --input output/ledger.csv

# 只看科室统计
python main.py summary --input output/ledger.csv --by-department

# 只看类型统计
python main.py summary --input output/ledger.csv --by-type
```

### query — 台账查询

```bash
python main.py query --input <台账文件> [选项]
```

**可选参数：**
- `--input`：台账文件路径（默认使用 `output/ledger.csv`）
- `--patient-id`：按患者ID精确查询
- `--department`：按科室模糊查询
- `--type`：按差异类型查询
- `--min-amount`：最小差异金额（筛选金额大于等于此值的记录）
- `--max-amount`：最大差异金额（筛选金额小于等于此值的记录）

**示例：**
```bash
# 查询内科所有差异
python main.py query --input output/ledger.csv --department 内科

# 查询差异金额大于1000的记录
python main.py query --input output/ledger.csv --min-amount 1000

# 查询特定患者
python main.py query --input output/ledger.csv --patient-id P001
```

### 全局选项

```bash
python main.py --help      # 查看帮助
python main.py --version   # 查看版本
```

## 环境变量

可通过 `.env` 文件配置（参考 `.env.example`）：
- `DATA_DIR`：数据目录（默认 `data/`）
- `LOG_LEVEL`：日志级别（默认 `INFO`，可选 DEBUG/INFO/WARNING/ERROR）
- `OUTPUT_DIR`：输出目录（默认 `output/`）
- `CONFIG_PATH`：配置文件路径（默认 `config.yaml`）

创建 `.env` 文件：
```bash
cp .env.example .env
```

## 输出格式

台账包含以下字段：
- 差异ID
- 患者ID
- 住院号
- 科室
- 差异类型
- 差异金额（HIS金额 - 医保金额，正值为HIS多收，负值为HIS少收）
- HIS金额
- 医保金额
- 原因描述

**汇总统计说明：**
- 按科室汇总：各科室差异总金额、差异条目数、平均差异金额
- 按类型汇总：各类型差异总金额、差异条目数、占比

**Excel输出样式：**
- 表头加粗、浅蓝背景色
- 差异金额为正显示蓝色（多收）、为负显示红色（少收）
- 按科室分组显示
- 自动调整列宽

## 常见问题

**Q1: 运行时提示「找不到数据文件」？**
> 请确认文件路径正确，或使用绝对路径。也可通过 `DATA_DIR` 环境变量指定数据目录。

**Q2: 如何处理数据加载失败的情况？**
> 使用 `--error-report` 参数，工具会将加载失败的记录单独导出，便于人工核查和修正数据。

**Q3: 支持哪些HIS系统导出的数据格式？**
> 支持标准CSV、Excel格式。工具会自动推断常见字段名（收费项目代码、收费项目名称、数量、单价、金额等），如字段名差异较大，请参考 `config.yaml` 中的字段映射配置。

**Q4: 医保回盘数据与HIS数据如何匹配？**
> 按「患者ID + 住院号 + 收费项目代码」三键联合匹配，匹配不上时会在台账中标记为「未匹配」，便于人工追溯。

**Q5: 如何在科室整改中使用台账？**
> 台账支持按科室筛选输出，可使用 `--department` 参数直接导出特定科室的差异清单，便于科室对账和整改反馈。

**Q6: 差异金额的正负代表什么含义？**
> 差异金额 = HIS金额 - 医保金额。正值表示HIS多收了患者的费用（需追回或申诉），负值表示HIS少收了患者的费用（需补收或医保补差）。

**Q7: 工具支持批量处理多月度数据吗？**
> 当前版本适合单次对账分析。如需批量处理，可多次调用或结合 shell 脚本循环调用 `analyze` 命令。

---

## 支持作者

如果您觉得这个项目对您有帮助，欢迎打赏支持！
Wechat:gdgdmp
![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| 币种 | 地址 |
|------|------|
| BTC | `bc1qc0f5tv577z7yt59tw8qaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
