import csv
import hashlib
import io
import tempfile
from contextlib import contextmanager


@contextmanager
def snapshot(path):
    """Hash the same bytes that will be read, even if the source is replaced."""
    digest = hashlib.sha256()
    with open(path, "rb") as source, tempfile.TemporaryFile() as copy:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
            copy.write(chunk)
        copy.seek(0)
        yield copy, digest.hexdigest()


def validate_csv_header(source):
    """Reject ambiguous names before pandas renames duplicate columns."""
    source.seek(0)
    header = next(csv.reader(io.StringIO(source.readline().decode("utf-8-sig"))), [])
    names = [name.strip() for name in header]
    source.seek(0)
    if len(names) != len(set(names)):
        raise ValueError("CSV must contain unique column names")
