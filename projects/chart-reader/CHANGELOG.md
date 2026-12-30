# Changes

## 1.1.0, December 30, 2026

- The review of Codex found ten faults, and nine could be repeated. All nine are fixed, with a test:
- Very small and very large numbers count too. Before, 1e-160 was called no number.
- A last row with only blank cells is counted, and a last row with too many cells is refused.
- Labels never show the same text for two different numbers. Numbers that lie extremely close together no longer stop the charts.
- Long names keep their unit, the names of columns are never the same twice, and a semicolon in a name is allowed.
- The tenth was that the lower chart leaves out points of a very long file. It stays so, because drawing all 150,000 takes minutes and looks the same. The README says so now.

## 1.0.0, December 30, 2026

- First version: two charts, nine numbers and every cell of one column.
