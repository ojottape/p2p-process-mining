import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "run_sql", Path(__file__).resolve().parents[1] / "scripts" / "run_sql.py"
)
run_sql = importlib.util.module_from_spec(spec)
spec.loader.exec_module(run_sql)


def test_statements_drops_comments_and_empty_chunks():
    sql = """
    -- header comment
    SELECT 1;

    -- second query
    SELECT 2 AS two;
    -- trailing comment
    """
    assert run_sql.statements(sql) == ["SELECT 1", "SELECT 2 AS two"]
