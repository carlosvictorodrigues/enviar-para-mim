import json
import re
import shutil
import threading
import time
import uuid

LIMIT = 1024 * 1024
RETENTION_DAYS = (0, 7, 30, 90)
DAY_MS = 86_400_000
MIN_TIME_MS = 946_684_800_000  # Ano 2000. Rejeita datas nulas ou em segundos.
VALID = re.compile("[a-f0-9]{32}")
RESERVED = re.compile(r"^(CON|PRN|AUX|NUL|COM[0-9¹²³]|LPT[0-9¹²³])(\s*\.|$)", re.IGNORECASE)


def filename(s):
    s = (
        re.sub(r'[\x00-\x1f<>:"/\\|?*\u202a-\u202e\u2066-\u2069]', "_", s)
        .strip(" .")[:120]
        .rstrip(" .")
    )
    if RESERVED.match(s) or s.lower() in ("desktop.ini", "thumbs.db", "autorun.inf"):
        s = "_" + s
    return s or "arquivo"


def write(path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf8")
    tmp.replace(path)


def checked(path, base):
    return (
        path.resolve().is_relative_to(base.resolve())
        and not path.is_symlink()
        and not path.is_junction()
    )


def retention_value(days):
    if type(days) is not int or days not in RETENTION_DAYS:
        raise ValueError("Prazo de limpeza inválido.")
    return days


def load_record(d, base):
    if not VALID.fullmatch(d.name) or not checked(d, base) or (d / "excluido").exists():
        return
    p = d / "item.json"
    if not p.is_file() or not checked(p, base) or p.stat().st_size > LIMIT * 6 + 4096:
        return
    r = json.loads(p.read_text(encoding="utf8"))
    if (
        not isinstance(r, dict)
        or r.get("id") != d.name
        or not isinstance(r.get("source"), str)
        or not isinstance(r.get("time"), int)
    ):
        return
    if (
        r.get("kind") == "text"
        and isinstance(r.get("text"), str)
        and len(r["text"].encode()) <= LIMIT
    ):
        return r
    if (
        r.get("kind") == "file"
        and isinstance(r.get("name"), str)
        and r["name"] == filename(r["name"])
    ):
        p = d / "arquivo" / r["name"]
        if checked(p, base) and p.is_file() and r.get("size") == p.stat().st_size:
            return r


class Store:
    def __init__(self, root, drive):
        self.root = root
        self.drive = drive
        root.mkdir(parents=True, exist_ok=True)
        self.items = {}
        self.version = time.time_ns()
        self.online = False
        self.lock = threading.RLock()
        self.wake = threading.Event()
        self._policy = root.parent / "retencao.json"
        self._next_expiry = 0
        self.retention_days = 0
        try:
            if checked(self._policy, root.parent):
                value = json.loads(self._policy.read_text(encoding="utf8"))
                self.retention_days = retention_value(value)
        except (OSError, ValueError):
            pass
        self.read(root)

    def set_retention(self, days):
        retention_value(days)
        with self.lock:
            write(self._policy, days)
            self.retention_days = days
            self._next_expiry = 0
            self.version += 1
        self.wake.set()

    def _expired(self, days):
        if not retention_value(days):
            return []
        cutoff = time.time_ns() // 1_000_000 - days * DAY_MS
        with self.lock:
            return [
                (key, r, d)
                for key, (r, d) in self.items.items()
                if type(r["time"]) is int and MIN_TIME_MS <= r["time"] <= cutoff
            ]

    def expired_count(self, days):
        return len(self._expired(days))

    def expire(self):
        days = self.retention_days
        count = 0
        for key, record, directory in self._expired(days):
            try:
                # O Drive pode ter mudado desde a leitura do histórico.
                if load_record(directory, directory.parent) != record:
                    continue
                with self.lock:
                    if self.retention_days != days:
                        break
                    if self.items.get(key) != (record, directory):
                        continue
                    self.delete(key)
                    count += 1
            except (OSError, ValueError, TypeError):
                continue
        return count

    def read(self, base):
        for d in base.iterdir():
            try:
                if not VALID.fullmatch(d.name):
                    continue
                with self.lock:
                    if d.name in self.items:
                        continue
                r = load_record(d, base)
                if r:
                    with self.lock:
                        self.items[d.name] = (r, d)
                        self.version += 1
            except (OSError, ValueError, TypeError):
                continue

    def add(self, source, text=None, file=None, name=None, pin=False):
        key = uuid.uuid4().hex
        d = self.root / key
        d.mkdir()
        r = {"id": key, "time": time.time_ns() // 1000000, "source": source}
        if text is not None:
            if not text.strip() or "\0" in text or len(text.encode()) > LIMIT:
                d.rmdir()
                raise ValueError("Texto vazio, inválido ou acima de 1 MB.")
            r.update(kind="text", text=text, size=len(text.encode()))
        else:
            name = filename(name)
            (d / "arquivo").mkdir()
            file.replace(d / "arquivo" / name)
            r.update(kind="file", name=name, size=(d / "arquivo" / name).stat().st_size)
            if pin:
                # Caminho estável no CF_HDROP mesmo quando o histórico migra para o Drive.
                dest = self.root.parent / "copias" / key / name
                dest.parent.mkdir(parents=True, exist_ok=True)
                try:
                    dest.hardlink_to(d / "arquivo" / name)
                except OSError:
                    shutil.copyfile(d / "arquivo" / name, dest)
        write(d / "item.json", r)
        with self.lock:
            self.items[key] = (r, d)
            self.version += 1
        self.wake.set()
        return key

    def all(self):
        with self.lock:
            return sorted(
                [v[0] for v in self.items.values()],
                key=lambda r: r["time"],
                reverse=True,
            )

    def get(self, key):
        with self.lock:
            if key not in self.items:
                raise KeyError(key)
            r, d = self.items[key]
        if r["kind"] == "text":
            return r, None
        path = d / "arquivo" / r["name"]
        if not checked(path, d.parent) or not path.is_file():
            raise KeyError(key)
        return r, path

    def _remove_copy(self, record):
        if record["kind"] != "file":
            return
        copies = self.root.parent / "copias"
        folder = copies / record["id"]
        file = folder / record["name"]
        if (
            checked(copies, self.root.parent)
            and checked(folder, copies)
            and checked(file, folder)
            and file.is_file()
            and file.stat().st_size == record["size"]
        ):
            file.unlink(missing_ok=True)
            try:
                folder.rmdir()
            except OSError:
                pass

    def delete(self, key):
        with self.lock:
            if key not in self.items:
                raise KeyError(key)
            d = self.root / key
            d.mkdir(exist_ok=True)
            if not checked(d, self.root) or not checked(d / "excluido", d):
                raise ValueError()
            self._remove_copy(self.items[key][0])
            (d / "excluido").touch()
            self.items.pop(key)
            self.version += 1
        self.wake.set()

    @staticmethod
    def purge(d):
        if not checked(d, d.parent):
            return
        p = d / "item.json"
        if p.exists() and checked(p, d):
            r = json.loads(p.read_text(encoding="utf8"))
            if not isinstance(r, dict) or r.get("id") != d.name:
                return
            name = r.get("name")
            if r.get("kind") == "file" and isinstance(name, str) and name == filename(name):
                f = d / "arquivo" / name
                if (
                    checked(f.parent, d)
                    and checked(f, f.parent)
                    and f.is_file()
                    and f.stat().st_size == r.get("size")
                ):
                    f.unlink(missing_ok=True)
            p.unlink()
        for folder in [d / "arquivo", d]:
            try:
                if checked(folder, folder.parent):
                    folder.rmdir()
            except OSError:
                pass

    def sync(self):
        drive = self.drive
        if not drive or not drive.parent.is_dir():
            for d in self.root.iterdir():
                if VALID.fullmatch(d.name) and (d / "excluido").exists():
                    self.purge(d)
            self.online = False
            return
        drive.mkdir(exist_ok=True)
        if not checked(drive, drive.parent):
            raise ValueError()
        for src in self.root.iterdir():
            if not VALID.fullmatch(src.name) or not checked(src, self.root):
                continue
            dst = drive / src.name
            if not checked(dst, drive):
                continue
            if (src / "excluido").exists():
                dst.mkdir(exist_ok=True)
                (dst / "excluido").touch()
                self.purge(dst)
                self.purge(src)
                (src / "excluido").unlink(missing_ok=True)
                try:
                    src.rmdir()
                except OSError:
                    pass
                continue
            with self.lock:
                active = self.items.get(src.name)
            if not active or active[1] != src:
                continue
            r = active[0]
            dst.mkdir(exist_ok=True)
            if not (dst / "excluido").exists():
                if r["kind"] == "file":
                    target = dst / "arquivo"
                    target.mkdir(exist_ok=True)
                    if not checked(target, drive):
                        raise ValueError()
                    tmp = dst / "transferindo.part"
                    shutil.copyfile(src / "arquivo" / r["name"], tmp)
                    tmp.replace(target / r["name"])
                write(dst / "item.json", r)
                if not load_record(dst, drive):
                    continue
            with self.lock:
                if self.items.get(src.name) != active:
                    continue
                self.items[src.name] = (r, dst)
            self.purge(src)
        self.read(drive)
        with self.lock:
            imported = [(k, d) for k, (_, d) in self.items.items() if d.parent == drive]
        gone = [k for k, d in imported if (d / "excluido").exists()]
        with self.lock:
            for k in gone:
                if k in self.items:
                    self._remove_copy(self.items[k][0])
                    self.items.pop(k)
                    self.version += 1
        self.online = True

    def worker(self):
        while True:
            try:
                self.sync()
                with self.lock:
                    due = self.retention_days and time.monotonic() >= self._next_expiry
                    if due:
                        self._next_expiry = time.monotonic() + 3600
                if due:
                    self.expire()
            except Exception:
                self.online = False
            self.wake.wait(5)
            self.wake.clear()
