# Data

This directory contains optional generated demo data.

Generate a larger MySQL data script:

```cmd
python data\generate_data.py --users 100 --orders 300 --items 900
```

Generated primary keys start from `1001` by default, so this file can be imported after `sql/insert_data.sql` without primary key conflicts.

Default output:

```text
data/generated_data.sql
```
