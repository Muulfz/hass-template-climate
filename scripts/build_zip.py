"""Build flat climate_template.zip (HACS zip_release layout) and validate it."""
import json
import sys
import zipfile
from pathlib import Path

src = Path("custom_components/climate_template")
out = Path(sys.argv[1] if len(sys.argv) > 1 else "climate_template.zip")
manifest = json.loads((src / "manifest.json").read_text(encoding="utf-8"))
assert manifest["domain"] == "climate_template"
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
    for p in sorted(src.rglob("*")):
        if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc":
            z.write(p, p.relative_to(src).as_posix())
with zipfile.ZipFile(out) as z:
    assert z.testzip() is None
    names = z.namelist()
    assert "manifest.json" in names, names
    assert json.loads(z.read("manifest.json"))["version"] == manifest["version"]
print("zip OK:", out, manifest["version"], names)
