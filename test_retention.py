import json
import time

import pytest

from store import DAY_MS, Store


def age(store, key, milliseconds):
    record, folder = store.items[key]
    record["time"] = milliseconds
    (folder / "item.json").write_text(json.dumps(record), encoding="utf8")


def test_retention_disabled_and_local(tmp_path):
    root = tmp_path / "desktop" / "pendentes"
    store = Store(root, None)
    key = store.add("PC", text="antigo")
    age(store, key, time.time_ns() // 1_000_000 - 100 * DAY_MS)
    assert store.retention_days == 0
    assert store.expired_count(0) == store.expire() == 0
    assert store.expired_count(90) == 1
    store.set_retention(90)
    assert Store(root, None).retention_days == 90
    assert Store(tmp_path / "notebook" / "pendentes", None).retention_days == 0
    for invalid in (-1, 1, False, 7.0, "7", None):
        with pytest.raises(ValueError):
            store.set_retention(invalid)
        with pytest.raises(ValueError):
            store.expired_count(invalid)
    assert Store(root, None).retention_days == 90
    store.set_retention(0)
    assert Store(root, None).expire() == 0
    for corrupt in ("", "true", "1", "7.0", "{}"):
        (root.parent / "retencao.json").write_text(corrupt, encoding="utf8")
        restored = Store(root, None)
        assert restored.retention_days == restored.expire() == 0
        assert restored.get(key)[0]["text"] == "antigo"


def test_expiry_propagates_and_only_removes_managed_files(tmp_path):
    drive = tmp_path / "drive"
    desktop = Store(tmp_path / "pc" / "pendentes", drive)
    notebook = Store(tmp_path / "note" / "pendentes", drive)
    src = tmp_path / "upload"
    src.write_bytes(b"pdf")
    key = desktop.add("iPhone", file=src, name="teste.pdf", pin=True)
    text = desktop.add("PC", text="ainda recente")
    now = time.time_ns() // 1_000_000
    age(desktop, key, now - 32 * DAY_MS)
    age(desktop, text, now - 8 * DAY_MS)
    desktop.sync()
    notebook.sync()
    folders = []
    for store in (desktop, notebook):
        folder = store.root.parent / "copias" / key
        folder.mkdir(parents=True, exist_ok=True)
        if store is notebook:
            (folder / "teste.pdf").write_bytes(b"pdf")
        (folder / "outro.pdf").write_bytes(b"personal")
        folders.append(folder)
    assert desktop.expired_count(7) == 2
    assert desktop.expired_count(30) == 1
    assert desktop.expired_count(90) == 0
    desktop.set_retention(30)
    assert desktop.expire() == 1
    assert desktop.expire() == 0
    desktop.sync()
    notebook.sync()
    assert [r["id"] for r in desktop.all()] == [text]
    assert notebook.all() == desktop.all()
    assert (drive / key / "excluido").exists()
    assert not (drive / key / "arquivo" / "teste.pdf").exists()
    for folder in folders:
        assert not (folder / "teste.pdf").exists()
        assert (folder / "outro.pdf").read_bytes() == b"personal"


def test_invalid_times_and_replaced_records_survive(tmp_path):
    store = Store(tmp_path / "pendentes", None)
    now = time.time_ns() // 1_000_000
    for invalid in (0, -1, True, now // 1000, now * 1000, now + DAY_MS):
        age(store, store.add("PC", text="preservar"), invalid)
    store.set_retention(7)
    assert store.expired_count(7) == 0
    stale = store.add("PC", text="atualizado")
    age(store, stale, now - 12 * DAY_MS)
    path = store.root / stale / "item.json"
    updated = json.loads(path.read_text(encoding="utf8"))
    updated["time"] = now
    path.write_text(json.dumps(updated), encoding="utf8")
    valid = store.add("PC", text="expirado")
    age(store, valid, now - 7 * DAY_MS)
    assert store.expire() == 1
    store.sync()
    assert path.is_file()
    assert not (store.root / valid / "item.json").exists()
    assert len(store.all()) == 7


def test_worker_applies_policy_offline_and_syncs_on_reconnect(tmp_path, monkeypatch):
    drive = tmp_path / "drive" / "historico"
    store = Store(tmp_path / "pc" / "pendentes", drive)
    key = store.add("PC", text="expirado")
    age(store, key, time.time_ns() // 1_000_000 - 8 * DAY_MS)
    store.set_retention(7)
    # Simula dois ciclos sem esperar nem deixar uma thread aberta.
    cycles = iter([True])
    monkeypatch.setattr(store.wake, "wait", lambda timeout: next(cycles))
    with pytest.raises(StopIteration):
        store.worker()
    assert not store.all()
    assert (store.root / key / "excluido").exists()
    assert not (store.root / key / "item.json").exists()
    drive.parent.mkdir()
    store.sync()
    assert (drive / key / "excluido").exists()
    assert not (store.root / key).exists()
