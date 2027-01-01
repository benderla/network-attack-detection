import hashlib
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

