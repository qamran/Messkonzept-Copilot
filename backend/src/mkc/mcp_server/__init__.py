"""The read-only MCP server for the catalogue (MKC-54, feature 76; decisions 222 to 224).

- `catalogue`: the three tools as plain functions over a SQLAlchemy engine (no `mcp` import).
- `limits`: the per-session call limit, which stands for a rate limit.
- `server`: the MCP server (stdio only) that wraps them; `mkc mcp serve` starts it.
"""
