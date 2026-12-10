#!/usr/bin/env python3
"""
package_project.py
Creates a clean, production-ready ZIP archive of the Model Benchmarking Platform
to hand over to your Tech Lead, excluding heavy local folders like .venv, node_modules,
and storage cache.
"""
import os, zipfile
from pathlib import Path

def create_package():
    root = Path(__file__).resolve().parent
    out_zip = root.parent / "model-benchmarking-platform.zip"
    
    exclude_dirs = {".venv", "node_modules", "storage", "__pycache__", ".pytest_cache", "dist", ".git"}
    exclude_files = {".DS_Store", "Thumbs.db"}

    print(f"Packaging project from: {root}")
    print(f"Creating archive: {out_zip}")
    
    count = 0
    with zipfile.ZipFile(out_zip, "w", zipfile.ZIP_DEFLATED) as z:
        for folder, dirs, files in os.walk(root):
            dirs[:] = [d for d in dirs if d not in exclude_dirs]
            for f in files:
                if f in exclude_files or f.endswith(".pyc") or f.endswith(".log"):
                    continue
                file_path = Path(folder) / f
                arcname = file_path.relative_to(root)
                z.write(file_path, arcname)
                count += 1
                
    size_mb = out_zip.stat().st_size / (1024 * 1024)
    print(f"\n Successfully packaged {count} files!")
    print(f" Archive path: {out_zip}")
    print(f" Archive size: {size_mb:.1f} MB (Ready to share with Tech Lead)")

if __name__ == "__main__":
    create_package()
