# MySQL 到 YMatrix 迁移与校验工具报告

## 目录

1. 方案设计
2. 实现说明
3. 测试过程
4. 测试结果
5. 问题和风险
6. 后续改进方向

## 1. 方案设计

本项目实现一个 Python 命令行工具，用于将 MySQL 数据库 `migration_source` 中的表结构和数据迁移到 YMatrix 数据库 `migration_demo`。YMatrix 通过 PostgreSQL 协议访问，因此目标端建表、写入和查询逻辑按照 PostgreSQL 兼容方式实现。

工具采用“读取结构 -> 生成 DDL -> 建表 -> 分批迁移 -> 校验 -> 输出报告”的流程。默认迁移表包括：

- `users`
- `orders`
- `order_items`

整体设计保持简单，不做 Web 页面、CDC 增量同步和复杂并发调度，重点满足笔试项目对全量迁移和结果校验的要求。

核心模块划分如下：

| 模块 | 职责 |
| --- | --- |
| `config.py` | 读取并校验 YAML 配置 |
| `logger.py` | 初始化控制台和文件日志 |
| `mysql_client.py` | 连接 MySQL，执行查询和分批读取 |
| `ymatrix_client.py` | 连接 YMatrix，执行 DDL、批量写入和分批读取 |
| `schema_reader.py` | 从 MySQL `information_schema` 读取表结构 |
| `type_mapping.py` | MySQL 类型到 YMatrix 类型映射 |
| `ddl_generator.py` | 生成 YMatrix 建表 SQL |
| `table_creator.py` | 执行目标库建表 |
| `migrator.py` | 分批读取和批量写入数据 |
| `validator.py` | 行数、checksum 和抽样比对 |
| `reporter.py` | 输出 JSON 和 Markdown 报告 |
| `cli.py` | 命令行入口和流程编排 |

## 2. 实现说明

### 配置和命令行

工具使用 YAML 配置文件描述源库、目标库、迁移表、批大小、校验选项和输出路径。用户复制 `config.example.yaml` 为 `config.yaml` 后填写真实连接信息。

默认命令如下：

```cmd
set PYTHONPATH=src
python -m migration_tool.cli --config config.yaml
```

不带动作参数时，工具会执行完整流程：

```text
建表 -> 分批迁移数据 -> 校验 -> 输出报告
```

同时保留调试命令：

```cmd
python -m migration_tool.cli --config config.yaml --show-schema
python -m migration_tool.cli --config config.yaml --show-ddl
python -m migration_tool.cli --config config.yaml --create-tables
python -m migration_tool.cli --config config.yaml --migrate-data
python -m migration_tool.cli --config config.yaml --validate
```

### 表结构读取

工具从 MySQL `information_schema.columns` 和 `information_schema.key_column_usage` 读取字段信息和主键信息，转换为内部的 `TableSchema` 和 `ColumnSchema`。

读取的字段元数据包括字段名、MySQL 数据类型、完整字段类型、字段顺序、是否可空、默认值、字符长度、数值精度、小数位、时间精度和 `extra` 信息。

### 类型映射和建表

当前支持的类型映射如下：

| MySQL 类型 | YMatrix/PostgreSQL 类型 |
| --- | --- |
| `int` | `INTEGER` |
| `bigint` | `BIGINT` |
| `varchar(n)` | `VARCHAR(n)` |
| `text` | `TEXT` |
| `datetime` | `TIMESTAMP` |
| `timestamp` | `TIMESTAMP` |
| `decimal(p,s)` | `NUMERIC(p, s)` |

生成 DDL 时保留字段顺序、`NOT NULL` 和主键约束。`AUTO_INCREMENT`、`ON UPDATE CURRENT_TIMESTAMP`、普通索引和外键不作为最小版本目标。

### 分批迁移

数据迁移采用“多表顺序执行、单表内部分批”的方式：

```text
users 第 1 批 -> 写入 YMatrix
users 第 2 批 -> 写入 YMatrix
orders 第 1 批 -> 写入 YMatrix
...
```

MySQL 端使用 `fetchmany(batch_size)` 分批读取，YMatrix 端使用 `executemany()` 批量写入。内存中只保留当前批次数据，不会一次加载整张表。

### 校验和报告

校验包括三类：

- 行数校验：比较源表和目标表 `COUNT(*)`
- SHA-256 checksum：按主键稳定排序后分批读取，统一序列化整表数据并计算摘要
- 抽样比对：按主键排序抽取固定数量样本行，逐字段比较

报告输出到：

```text
results/migration_report.json
results/migration_report.md
```

Markdown 报告包含执行摘要、配置、建表结果、迁移结果、校验结果和逐表详情。

## 3. 测试过程

项目使用 pytest 编写测试，测试范围覆盖核心模块。

执行测试命令：

```cmd
python -m pytest
```

主要测试内容包括：

| 测试文件 | 覆盖内容 |
| --- | --- |
| `test_config.py` | YAML 配置读取和必填项校验 |
| `test_db_clients.py` | MySQL/YMatrix 连接封装、DDL 执行、批量写入、分批读取 |
| `test_schema_reader.py` | `information_schema` 表结构解析 |
| `test_type_mapping.py` | MySQL 到 YMatrix 类型映射 |
| `test_ddl_generator.py` | 建表 SQL 和删除表 SQL 生成 |
| `test_table_creator.py` | 建表流程和单表失败隔离 |
| `test_migrator.py` | 分批读取、批量写入和多表迁移 |
| `test_validator.py` | 行数校验、checksum 校验、抽样比对 |
| `test_reporter.py` | JSON/Markdown 报告生成 |
| `test_cli.py` | 默认完整流程判断 |

测试中使用 fake client 模拟数据库行为，避免单元测试依赖真实 MySQL 或 YMatrix 环境。

## 4. 测试结果

当前完整测试结果：

```text
37 passed
```

工具当前支持的主要命令已经通过本地测试：

```cmd
python -m migration_tool.cli --help
python -m migration_tool.cli --config config.example.yaml --show-schema
python -m migration_tool.cli --config config.yaml --create-tables
python -m migration_tool.cli --config config.yaml --migrate-data
python -m migration_tool.cli --config config.yaml --validate
python -m migration_tool.cli --config config.yaml
```

其中 `config.example.yaml` 仅用于展示配置结构。连接真实数据库时需要使用填写真实账号密码的 `config.yaml`。

## 5. 问题和风险

### 类型兼容风险

当前只支持题目要求的基础类型。如果源表出现 `json`、`blob`、`enum` 等类型，工具会抛出明确错误，不做隐式转换。

### 自增字段风险

MySQL 的 `AUTO_INCREMENT` 没有在最小版本中转换为 YMatrix 序列。当前迁移策略是迁移已有主键值，适用于全量迁移和校验场景。

### checksum 序列化风险

不同数据库驱动返回的时间、Decimal、NULL 表示可能存在差异。当前实现对 `Decimal`、时间类型、bytes 和 NULL 做了统一序列化，降低误判风险。

### 建表覆盖风险

当 `drop_if_exists: true` 时，工具会先删除目标端同名表再建表。该配置适合笔试和演示环境，生产环境应谨慎使用。

### 单表失败处理

工具按表捕获异常，单表失败不会阻止后续表执行。但如果数据库连接本身失败，流程会提前终止。

## 6. 后续改进方向

- 支持更多 MySQL 类型，例如 `date`、`time`、`json`、`blob`、`enum`。
- 支持普通索引和外键迁移。
- 为 `AUTO_INCREMENT` 字段生成目标端序列。
- 优化大表迁移方式，使用主键游标分页。
- 增加更详细的性能统计，例如每张表耗时、每批耗时和写入速率。
- 增加断点续传能力。
- 增加更细粒度的数据差异报告。
