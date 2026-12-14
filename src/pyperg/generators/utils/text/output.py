"""Writing a backend's files, confined to the directory asked for.

A backend says *what* it generates as a mapping from relative path to text, and
touches no file system. Writing happens here, once, for two reasons:

- **Safety.** A grammar is untrusted input, and its own names reach file names
  (`> name(../../x)`). Whatever a backend does to make a name presentable, the
  check that a path stays inside the output directory is made here, for every
  backend, so none can forget it.
- **All or nothing.** Every path is checked before the first file is written, so
  a rejected path leaves no half-written output behind.
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

from ....diagnostics.errors import GeneratorError

#: What a backend hands over to be written: each file's path relative to the
#: output directory (forward slashes, as in `syntaxes/Toy.tmLanguage.json`), and
#: its whole text. Order is kept, so the first file listed is the first reported.
GeneratedFiles = Mapping[str, str]


def path_inside(out_dir: Path, relative: str) -> Path:
    """`out_dir / relative`, rejected unless it names a file inside `out_dir`.

    The comparison is made on resolved paths, so `..`, an absolute path and a
    symbolic link leading out are all caught, and the directory itself is not a
    file. The path returned is the unresolved one, which reads the way the user
    spelled `out_dir`.
    """
    root = out_dir.resolve()
    target = (root / relative).resolve()
    if target == root or not target.is_relative_to(root):
        raise GeneratorError(
            f"the output file {relative!r} would be written outside {str(out_dir)!r}"
        )
    return out_dir / relative


def write_files(out_dir: Path, files: GeneratedFiles) -> list[Path]:
    """Write every file under `out_dir` as UTF-8 and return the paths, in order.

    Directories are created as needed. Nothing is written when any path leaves
    `out_dir`.
    """
    # 1. Check every path before touching the file system.
    paths = [path_inside(out_dir, relative) for relative in files]

    # 2. Write.
    for path, text in zip(paths, files.values()):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return paths
