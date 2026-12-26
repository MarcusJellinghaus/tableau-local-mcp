# Step 21: connection

## LLM prompt

Read `pr_info/steps/summary.md`, then this file. Implement step 21 only: cases and tests first,
then the code, until they and all project checks pass. Make exactly one commit.

## WHERE

- `src/tableau_local_mcp/tools/workbook.py` (`tableau_modify_connection`)
- Tests: `tests/schema_cases/cases_datasource.py`, `tests/tools/test_workbook.py`

## WHAT

On a federated datasource the tool changes the connection inside the only
`<named-connection>`, not the outer `<connection class='federated'>`:

```python
def _target_connection(ds: etree._Element) -> etree._Element:
    """Return the connection to edit: the only named connection of a federated datasource,
    else the datasource's own <connection>.

    Raises:
        ValueError: No connection; or several named connections, listing their captions
            (or names).
    """
```

## HOW

- `conn = ds.find("connection")`; if `conn.get("class") == "federated"`:
  `named = conn.findall("named-connections/named-connection")`; one → its `connection`
  child; several → `Error: Datasource '…' has several connections: A, B. …`; none → `conn`.
- Docstring: names the federated behaviour.

## ALGORITHM

```
conn = ds.find("connection") or raise
if conn.get("class") != "federated": return conn
named = conn.findall("named-connections/named-connection")
if len(named) > 1: raise ValueError(listing)
return named[0].find("connection") if named else conn
```

## DATA

Reply as today (old → new values of the edited connection).

## TESTS

- Cases: `prepare` gives the Sales datasource a federated connection with one named
  connection (`class='textscan'`, `filename='a.csv'`); set `filename='b.csv'` (xpath on the
  named connection's `connection/@filename`).
- `test_workbook.py`: two named connections → `Error` listing both; the outer federated
  connection is unchanged.
- Slow / integration tests: none.
