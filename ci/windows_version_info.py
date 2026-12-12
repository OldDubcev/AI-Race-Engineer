"""Create PyInstaller Windows VERSIONINFO resources for both native EXEs.

This resource is visible in Explorer > Properties > Details. It is not
Authenticode signing and conveys no publisher identity verification.
"""
import pathlib

def build_version_file(out_dir, *, product, description, original_filename, version):
    """Write a deterministic UTF-8 PyInstaller VSVersionInfo spec."""
    parts = version.split(".")
    if not 1 <= len(parts) <= 4 or any(not part.isdecimal() for part in parts):
        raise ValueError("Invalid dotted numeric Windows file version")
    numbers = tuple(int(part) for part in parts) + (0,) * (4 - len(parts))
    if any(n > 65535 for n in numbers):
        raise ValueError("Windows version component exceeds 65535")
    numeric = ".".join(str(n) for n in numbers)
    strings = {
        "CompanyName": "AI Race Engineer Project",
        "FileDescription": description,
        "FileVersion": numeric,
        "InternalName": pathlib.Path(original_filename).stem,
        "LegalCopyright": "Copyright (c) 2026 AI Race Engineer contributors",
        "OriginalFilename": original_filename,
        "ProductName": product,
        "ProductVersion": numeric,
    }
    entries = ",\n                    ".join(
        f"StringStruct({key!r}, {value!r})" for key, value in strings.items()
    )
    content = (
        "VSVersionInfo(\n"
        "  ffi=FixedFileInfo(\n"
        f"    filevers={numbers!r}, prodvers={numbers!r},\n"
        "    mask=0x3f, flags=0x0, OS=0x40004, fileType=0x1, subtype=0x0,\n"
        "    date=(0, 0)),\n"
        "  kids=[StringFileInfo([StringTable('040904B0', [\n"
        f"                    {entries}\n"
        "  ])]), VarFileInfo([VarStruct('Translation', [1033, 1200])])])\n"
    )
    out_dir = pathlib.Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / (pathlib.Path(original_filename).stem.replace(" ", "-") + "-version.txt")
    path.write_text(content, encoding="utf-8")
    return path
