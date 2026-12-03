"""Refuses a build that would publish something about the PC it was made on.

  python tools/check_private.py dist\\CapsTalk

Reads, byte by byte, every file git tracks and every file of the built program (also the Python
code packed inside its exe and the files inside any zip), and looks for this PC's user folder,
this project's folder and this PC's name, in ordinary text and in Windows' two-byte text.
build.bat runs it before anything is zipped, and stops when it finds one.

Why it exists: on 2026-12-02 a compiled Python file was copied into THIRD_PARTY_NOTICES.txt as if
it were a licence, and with it the folder path of the PC that built it. A text search missed it,
because git treats such a file as binary and skips it. So this reads bytes, and tests itself.
"""
import io
import marshal
import os
import subprocess
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BACKSLASH = chr(92)


def without_drive(path):
    return os.path.splitdrive(os.path.abspath(path))[1].strip(BACKSLASH + "/")


def needles():
    """{what it is: [byte strings]}, all lower case."""
    places = {
        "the user folder of this PC": without_drive(os.path.expanduser("~")),
        "the folder of this project": without_drive(ROOT),
    }
    inside_home = os.path.relpath(ROOT, os.path.expanduser("~"))
    if not inside_home.startswith(".") and not os.path.isabs(inside_home):
        places["the folder of this project, as seen from the user folder"] = inside_home
    found = {}
    for label, path in places.items():
        parts = [p for p in path.replace("/", BACKSLASH).split(BACKSLASH) if p]
        if len(parts) < 2:
            continue
        # the same path as Windows, Python source, JSON and web addresses write it
        texts = [sep.join(parts).lower() for sep in (BACKSLASH, "/", BACKSLASH * 2, "%5c")]
        found[label] = [t.encode(code) for t in texts for code in ("utf-8", "utf-16-le")]
    name = os.environ.get("COMPUTERNAME", "").lower()
    if len(name) >= 4:
        found["the name of this PC"] = [name.encode("utf-8"), name.encode("utf-16-le")]
    return found


NEEDLES = needles()


def hits(data):
    low = bytes(data).lower()
    return [label for label, forms in NEEDLES.items() if any(form in low for form in forms)]


def self_test():
    home = os.path.expanduser("~")
    assert hits(("x " + home + BACKSLASH + "AppData y").encode()), "does not find the user folder"
    assert hits((home.replace(BACKSLASH, "/") + "/x").encode()), "does not find it with forward slashes"
    assert hits((home + BACKSLASH + "x").encode("utf-16-le")), "does not find it in two-byte text"
    assert hits(os.path.join(ROOT, "main.py").upper().encode()), "does not find the project folder"
    assert not hits(b"An ordinary sentence, C:" + BACKSLASH.encode() + b"Users" + BACKSLASH.encode() + b"someone"), \
        "finds things that are not there"


def tracked_files():
    names = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, check=True).stdout
    for name in names.decode("utf-8").split("\0"):
        full = os.path.join(ROOT, name)
        if name and os.path.isfile(full):
            with open(full, "rb") as f:
                yield name, f.read()


def program_files(folder):
    for where, _, files in os.walk(folder):
        for name in files:
            full = os.path.join(where, name)
            shown = os.path.relpath(full, folder)
            with open(full, "rb") as f:
                data = f.read()
            yield shown, data
            if name.lower().endswith(".zip"):
                with zipfile.ZipFile(io.BytesIO(data)) as packed:
                    for inner in packed.namelist():
                        yield f"{shown} > {inner}", inner.encode() + b"\n" + packed.read(inner)
            if name.lower().endswith(".exe"):
                yield from packed_in_exe(full, shown)


def packed_in_exe(exe, shown):
    """The Python code and other pieces PyInstaller packs into the program's exe (compressed there,
    so reading the exe's own bytes would not show them)."""
    from PyInstaller.archive.readers import ArchiveReadError, CArchiveReader
    try:
        archive = CArchiveReader(exe)
    except ArchiveReadError:
        return  # an ordinary exe with nothing packed in it
    for name in archive.toc:
        piece = archive.extract(name)
        if isinstance(piece, (bytes, bytearray)):
            yield f"{shown} > {name}", bytes(piece)
        if name.endswith(".pyz"):
            modules = archive.open_embedded_archive(name)
            for module in modules.toc:
                code = modules.extract(module)
                code = code[1] if isinstance(code, tuple) else code
                if code is not None:
                    yield f"{shown} > {module}", marshal.dumps(code)


def main():
    self_test()
    bad, counts = [], []
    sources = [("files in the repository", tracked_files())]
    sources += [(f"files and packed pieces of {os.path.basename(p)}", program_files(p)) for p in sys.argv[1:]]
    for title, source in sources:
        count = 0
        for name, data in source:
            count += 1
            for label in hits(data):
                bad.append(f"{name}: {label}")
        counts.append(f"{count} {title}")
    print("read " + ", ".join(counts))
    if bad:
        print("STOP: these would publish something about this PC:")
        for line in bad[:40]:
            print("   " + line)
        return 1
    print("nothing about this PC in them")
    return 0


if __name__ == "__main__":
    sys.exit(main())
