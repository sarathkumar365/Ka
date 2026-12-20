from scripts.ui_demo_data import open_db, seed
from server.loops.tasks import TaskStore


def test_demo_data_has_every_screen_and_no_real_text(tmp_path):
    login = seed(tmp_path)
    db = open_db(tmp_path, login.username)
    assert len(db.list_conversations()) == 2 and db.list_pending() and TaskStore(db).all()
    assert login.password not in (tmp_path / "config.yaml").read_text()
