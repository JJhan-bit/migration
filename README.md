# MySQL 到 YMatrix 迁移与校验工具

## 目录

1. 项目目标
2. 环境依赖
3. 安装步骤
4. 配置说明
5. 运行方式
6. 示例输出
7. 已知限制

## 1. 项目目标

本项目是一个面向 MySQL 到 YMatrix 数据迁移的 Python 命令行工具，目标是将 MySQL 数据库 `migration_source` 中的表结构和数据迁移到通过 PostgreSQL 协议连接的 YMatrix 数据库 `migration_demo`，并对迁移结果进行校验和报告输出。

当前支持的核心能力包括：

- 从 MySQL `information_schema` 自动读取表结构。
- 自动生成 YMatrix/PostgreSQL 风格建表 SQL。
- 支持 `int`、`bigint`、`varchar`、`text`、`datetime`、`timestamp`、`decimal` 类型映射。
- 支持多表迁移，默认示例表为 `users`、`orders`、`order_items`。
- 单表内部使用分批读取和批量写入，避免一次加载整张表。
- 支持行数校验、SHA-256 checksum 校验和抽样比对。
- 输出 JSON 和 Markdown 迁移报告。
- 单张表失败不阻止后续表执行。

完整默认流程为：

```text
读取表结构 -> 生成建表 SQL -> 创建目标表 -> 分批迁移数据 -> 校验 -> 输出报告
```

## 2. 环境依赖

运行本项目需要准备三类环境：Python、数据库、命令行工具。

### 2.1 Python 环境

- Python 3.10 或以上
- 建议使用虚拟环境，避免和系统里其他 Python 项目互相影响

检查 Python 版本：

```cmd
python --version
```

如果输出版本低于 `3.10`，需要先安装 Python 3.10 或更高版本。

### 2.2 数据库环境

- MySQL 数据库：建议使用 MySQL 8.0.x，源库名为 `migration_source`
- YMatrix 数据库：版本为 YMatrix 5.2.1，通过 PostgreSQL 协议连接，目标库名为 `migration_demo`
- MySQL 命令行客户端，用于导入初始化 SQL 和生成数据

本项目当前本机验证的 MySQL 客户端版本为：

```text
MySQL 8.0.39
```

检查本机是否能使用 MySQL 命令，并查看 MySQL 客户端版本：

```cmd
mysql --version
```

如果提示 `mysql` 不是内部或外部命令，说明 MySQL 客户端没有安装，或者没有加入系统 `PATH`。

查看 MySQL 服务端版本：

```cmd
mysql -h 127.0.0.1 -P 3306 -u root -p -e "SELECT VERSION();"
```

查看 YMatrix 服务端版本时，可以在 YMatrix 客户端或兼容 PostgreSQL 协议的查询工具中执行：

```sql
SELECT version();
```

### 2.3 Python 依赖

项目运行需要以下 Python 包：

| 依赖 | 用途 |
| --- | --- |
| `PyYAML` | 读取 YAML 配置 |
| `PyMySQL` | 连接 MySQL |
| `psycopg2-binary` | 通过 PostgreSQL 协议连接 YMatrix |
| `pytest` | 执行测试 |

项目中的 `pyproject.toml` 已声明运行依赖和测试配置。

## 3. 安装步骤

建议按下面顺序准备环境和数据。

### 3.1 进入项目目录

先进入项目根目录：

```cmd
cd /d D:\实习\migration
```

如果你的项目放在其他路径，把上面的路径替换成自己的项目路径。

### 3.2 创建 Conda 环境

如果本机已经安装 Conda，可以直接创建 Python 3.10 环境。

先检查是否有 Conda：

```cmd
conda --version
```

如果能正常输出 Conda 版本，继续执行：

```cmd
conda create -n migration-tool python=3.10
```

启用环境：

```cmd
conda activate migration-tool
```

启用后检查 Python 版本：

```cmd
python --version
```

如果输出类似 `Python 3.10.x`，说明当前命令行已经在使用 Conda 环境中的 Python 3.10。

如果没有 Conda，或者 `conda --version` 无法执行，需要先安装 Python 3.10 以上版本，然后再继续后面的依赖安装步骤。

Python 官方下载地址：

```text
https://www.python.org/downloads/
```

### 3.3 安装项目依赖

先升级 pip：

```cmd
python -m pip install --upgrade pip
```

安装项目和运行依赖：

```cmd
python -m pip install -e .
```

安装完成后，检查命令是否可用：

```cmd
migration-tool --help
```

安装后可以直接使用命令：

```cmd
migration-tool --config config.yaml
```

查看命令帮助：

```cmd
migration-tool --help
```

如果不安装项目，也可以使用 `PYTHONPATH=src` 的方式运行：

```cmd
set PYTHONPATH=src
python -m migration_tool.cli --config config.yaml
```

### 3.4 准备配置文件

复制配置模板：

```cmd
copy config.example.yaml config.yaml
```

然后编辑 `config.yaml`，填写真实的 MySQL 和 YMatrix 账号、密码、host、端口和数据库名。

注意：`config.yaml` 里会包含真实账号密码，项目已经通过 `.gitignore` 忽略该文件，不建议提交到 Git。

### 3.5 初始化 MySQL 源库

先执行项目自带 SQL，创建源库和三张源表：

```cmd
mysql -h 127.0.0.1 -P 3306 -u root -p < sql\db.sql
mysql -h 127.0.0.1 -P 3306 -u root -p migration_source < sql\table.sql
```

如果只需要少量示例数据，可以导入原始数据：

```cmd
mysql -h 127.0.0.1 -P 3306 -u root -p migration_source < sql\insert_data.sql
```

### 3.6 生成并导入更多测试数据

当前项目提供了数据生成器，可以生成更多符合 `users`、`orders`、`order_items` 表结构的数据：

```cmd
python data\generate_data.py --users 100 --orders 300 --items 900
```

生成器默认从 `1001` 开始生成 `users.id`、`orders.id` 和 `order_items.id`，因此可以和 `sql/insert_data.sql` 中的初始数据一起使用，不会再和 `id=1`、`id=2`、`id=3` 冲突。

生成结果默认写入：

```text
data/generated_data.sql
```

导入生成数据：

```cmd
mysql -h 127.0.0.1 -P 3306 -u root -p migration_source < data\generated_data.sql
```

数据生成和导入完成后，再运行迁移工具。

## 4. 配置说明

配置文件使用 YAML 格式。主要配置项如下：

| 配置项 | 说明 |
| --- | --- |
| `source` | MySQL 源库连接信息 |
| `target` | YMatrix 目标库连接信息 |
| `migration.tables` | 需要迁移的表列表 |
| `migration.batch_size` | 每批读取和写入的数据量 |
| `migration.drop_if_exists` | 建表前是否删除目标端同名表 |
| `validation.enabled` | 是否启用校验 |
| `validation.checksum` | 是否启用 SHA-256 checksum 校验 |
| `validation.sample_compare` | 是否启用抽样比对 |
| `validation.sample_size` | 抽样行数 |
| `output` | 日志和报告输出路径 |

示例：

```yaml
source:
  type: mysql
  host: 127.0.0.1
  port: 3306
  user: root
  password: your_mysql_password
  database: migration_source
  charset: utf8mb4

target:
  type: ymatrix
  host: 127.0.0.1
  port: 5432
  user: your_ymatrix_user
  password: your_ymatrix_password
  database: migration_demo
  schema: public

migration:
  tables:
    - users
    - orders
    - order_items
  batch_size: 1000
  drop_if_exists: true
```

如果 `drop_if_exists: true`，工具建表前会先执行 `DROP TABLE IF EXISTS`。该配置适合测试和演示环境。

## 5. 运行方式

### 完整流程

默认命令会执行完整流程：

```cmd
migration-tool --config config.yaml
```

未安装项目时使用：

```cmd
set PYTHONPATH=src
python -m migration_tool.cli --config config.yaml
```

完整流程包括：

```text
建表 -> 分批迁移数据 -> 校验 -> 输出报告
```

### 调试命令

查看帮助：

```cmd
migration-tool --help
```

只检查数据库连接：

```cmd
python -m migration_tool.cli --config config.yaml --check-connections
```

只打印 MySQL 表结构：

```cmd
python -m migration_tool.cli --config config.yaml --show-schema
```

只生成并打印 YMatrix 建表 SQL：

```cmd
python -m migration_tool.cli --config config.yaml --show-ddl
```

只创建目标表：

```cmd
python -m migration_tool.cli --config config.yaml --create-tables
```

只迁移数据：

```cmd
python -m migration_tool.cli --config config.yaml --migrate-data
```

只执行校验：

```cmd
python -m migration_tool.cli --config config.yaml --validate
```

### 测试命令

```cmd
python -m pytest
```

当前测试覆盖配置读取、数据库客户端、表结构解析、类型映射、DDL 生成、建表、分批迁移、校验、报告和 CLI 默认流程。

## 6. 示例输出

### 控制台日志示例

```text
2026-07-05 20:30:57 [INFO] Loaded config: config.yaml
2026-07-05 20:30:57 [INFO] Source: 127.0.0.1/migration_source
2026-07-05 20:30:57 [INFO] Target: 127.0.0.1/migration_demo
2026-07-05 20:30:57 [INFO] Tables: users, orders, order_items
2026-07-05 20:30:57 [INFO] Batch size: 1000
2026-07-05 20:30:57 [INFO] Command finished.
```

### 建表 SQL 示例

```sql
CREATE TABLE public.users (
    id BIGINT NOT NULL,
    username VARCHAR(100) NOT NULL,
    email VARCHAR(200),
    profile TEXT,
    status INTEGER NOT NULL,
    created_at TIMESTAMP NOT NULL,
    updated_at TIMESTAMP,
    PRIMARY KEY (id)
);
```

### 输出文件

默认输出到 `results/`：

```text
results/migration.log
results/migration_report.json
results/migration_report.md
```

Markdown 报告包含：

- 执行摘要
- 运行配置
- 建表结果
- 数据迁移结果
- 校验结果
- 逐表详情
- 抽样不一致明细

## 7. 已知限制

- 当前只支持题目要求的基础类型：`int`、`bigint`、`varchar`、`text`、`datetime`、`timestamp`、`decimal`。
- 暂不迁移普通索引、外键和复杂约束。
- MySQL `AUTO_INCREMENT` 不转换为 YMatrix 序列，当前策略是迁移已有主键值。
- 暂不处理 CDC 增量同步。
- 暂不做复杂并发迁移。
- `drop_if_exists: true` 会删除目标端同名表，只建议在测试和演示环境使用。
- checksum 依赖统一序列化规则，极端类型或时区差异需要后续扩展处理。

