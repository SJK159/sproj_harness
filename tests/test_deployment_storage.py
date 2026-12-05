from harness.persistence import open_checkpointer


def test_checkpoint_environment_path_survives_reopen(tmp_path, monkeypatch):
    path = tmp_path / 'persistent' / 'checkpoints.db'
    monkeypatch.setenv('HARNESS_CHECKPOINT_DB', str(path))
    saver = open_checkpointer()
    saver.setup()
    saver.conn.execute('CREATE TABLE deployment_probe (value TEXT)')
    saver.conn.execute("INSERT INTO deployment_probe VALUES ('retained')")
    saver.conn.commit()
    saver.conn.close()
    reopened = open_checkpointer()
    assert reopened.conn.execute('SELECT value FROM deployment_probe').fetchone()[0] == 'retained'
    reopened.conn.close()
