from typer.testing import CliRunner
from crm_core.cli import app
from crm_core.db import get_db

def test_repeated_quick_add_requires_explicit_client_choice():
    runner = CliRunner()
    args = ["add", "Jane Doe", "Portfolio", "--pay", "0", "--url", "https://janedoe.example/"]
    assert runner.invoke(app, args).exit_code == 0
    repeated = runner.invoke(app, args)
    assert repeated.exit_code == 1
    assert "--client-id" in repeated.output and "--new-client" in repeated.output
    conn = get_db()
    assert conn.execute("SELECT count(*) FROM jobs").fetchone()[0] == 1
    assert conn.execute("SELECT count(*) FROM users").fetchone()[0] == 1
    first_id = conn.execute("SELECT user_id FROM jobs").fetchone()[0]
    new = runner.invoke(app, args + ["--new-client"])
    assert new.exit_code == 0, new.output
    ids = conn.execute("SELECT user_id FROM jobs ORDER BY id").fetchall()
    assert ids[0][0] != ids[1][0]
    existing = runner.invoke(app, args + ["--client-id", str(first_id)])
    assert existing.exit_code == 0, existing.output
    assert conn.execute("SELECT user_id FROM jobs ORDER BY id DESC LIMIT 1").fetchone()[0] == first_id
    assert conn.execute("SELECT count(*) FROM users").fetchone()[0] == 2
