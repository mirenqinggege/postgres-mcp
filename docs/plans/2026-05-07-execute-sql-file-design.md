---
date: 2026-05-07
title: execute_sql_file 工具设计
---

# execute_sql_file 工具设计

## 目标

添加新 MCP 工具 `execute_sql_file`，用于批量执行 SQL 迁移脚本文件。

## 工具定义

**名称**: `execute_sql_file`

**参数**:
- `file_path`: SQL 文件的绝对路径（必需）

**访问控制**:
- 仅在 `unrestricted` 模式下注册
- `restricted` 模式下该工具不可用

**描述**: 执行包含迁移脚本或 DDL 语句的 SQL 文件。整个文件作为单个事务执行，任何语句失败时回滚所有更改。

## 执行逻辑

### 1. 文件验证
- 验证路径是绝对路径（`os.path.isabs()`）
- 验证文件存在
- 读取文件内容

### 2. SQL 解析
- 使用 `pglast` 解析器分割语句
- 正确处理复杂语句（如 `CREATE FUNCTION` 内部分号）
- 过滤空语句和注释

### 3. 事务执行
- `BEGIN` 开启事务
- 逐条执行 SQL 语句
- 成功时 `COMMIT`
- 失败时 `ROLLBACK`

## 响应格式

### 成功
```
SQL 文件执行成功，共执行 12 条语句
```

### 失败
```
SQL 文件执行失败

失败语句（第 5 条）:
CREATE TABLE users (id INT PRIMARY KEY);

错误信息:
relation "users" already exists

已回滚所有更改
```

### 边界情况
- 文件为空/只含注释：返回 `SQL 文件为空，无语句执行`
- 不强制 `.sql` 后缀，只要内容是有效 SQL

## 代码位置

**新增文件**:
- `src/postgres_mcp/sql/sql_file_executor.py` - SQL 文件执行器类

**修改文件**:
- `src/postgres_mcp/server.py` - 注册新工具

## 类设计

```python
class SqlFileExecutor:
    def __init__(self, sql_driver: SqlDriver):
        self.sql_driver = sql_driver

    def parse_sql_statements(self, content: str) -> list[str]:
        """使用 pglast 解析 SQL 语句"""
        pass

    async def execute_file(self, file_path: str) -> tuple[bool, str, int]:
        """执行 SQL 文件，返回 (成功状态, 消息, 执行语句数)"""
        pass
```