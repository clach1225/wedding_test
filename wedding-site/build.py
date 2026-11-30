"""Render the wedding site to public/.

Usage:
    python build.py            # build once
    python build.py --serve    # build, serve on http://localhost:8000, rebuild on changes

Conventions:
    - templates/*.html are pages; files starting with "_" (e.g. _base.html) are
      layouts/partials and are not rendered on their own.
    - Everything in data/*.yaml is passed to every template, keyed by filename:
      data/schedule.yaml -> {{ schedule }}, data/faq.yaml -> {{ faq }}.
    - index.html -> public/index.html; any other page.html -> public/page/index.html
      (so the URL is /page/).
"""
import argparse
import functools
import http.server
import shutil
import threading
import time
from pathlib import Path
import os
import stat
import sys

import yaml
from jinja2 import Environment, FileSystemLoader, select_autoescape

ROOT = Path(__file__).parent
TEMPLATES = ROOT / "templates"
STATIC = ROOT / "static"
DATA = ROOT / "data"
OUT = ROOT / "public"


def load_data() -> dict:
    data = {}
    for path in sorted(DATA.glob("*.yaml")):
        with path.open(encoding="utf-8") as f:
            data[path.stem] = yaml.safe_load(f)
    return data


def build() -> None:
    env = Environment(
        loader=FileSystemLoader(TEMPLATES),
        autoescape=select_autoescape(["html"]),
    )
    context = load_data()

    if OUT.exists():
        remove_tree(OUT)
    OUT.mkdir()

    for template_path in sorted(TEMPLATES.glob("*.html")):
        if template_path.name.startswith("_"):
            continue
        html = env.get_template(template_path.name).render(**context)
        if template_path.stem == "index":
            target = OUT / "index.html"
        else:
            target = OUT / template_path.stem / "index.html"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(html, encoding="utf-8")
        print(f"  rendered {template_path.name} -> {target.relative_to(ROOT)}")

    if STATIC.exists():
        shutil.copytree(STATIC, OUT / "static")

    shutil.copy(ROOT / "staticwebapp.config.json", OUT / "staticwebapp.config.json")
    print("Build complete.")


def snapshot() -> dict:
    """Modification times of everything that feeds the build."""
    files = [p for d in (TEMPLATES, STATIC, DATA) for p in d.rglob("*") if p.is_file()]
    return {p: p.stat().st_mtime for p in files}


def watch(interval: float = 1.0) -> None:
    last = snapshot()
    while True:
        time.sleep(interval)
        current = snapshot()
        if current != last:
            last = current
            print("Change detected, rebuilding...")
            try:
                build()
            except Exception as exc:  # keep serving even if a template is broken
                print(f"Build failed: {exc}")


def serve(port: int) -> None:
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(OUT))
    threading.Thread(target=watch, daemon=True).start()
    with http.server.ThreadingHTTPServer(("localhost", port), handler) as httpd:
        print(f"Serving on http://localhost:{port}  (Ctrl+C to stop)")
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\nStopped.")

def _clear_readonly(func, path, *_):
    """Clear the read-only flag and retry (Windows)."""
    os.chmod(path, stat.S_IWRITE)
    func(path)


def remove_tree(path: Path, attempts: int = 5) -> None:
    kwargs = {"onexc": _clear_readonly} if sys.version_info >= (3, 12) else {"onerror": _clear_readonly}
    for i in range(attempts):
        try:
            shutil.rmtree(path, **kwargs)
            return
        except PermissionError:
            if i == attempts - 1:
                raise
            time.sleep(0.5)  # antivirus or indexers sometimes hold files briefly


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Build the wedding site.")
    parser.add_argument("--serve", action="store_true", help="serve public/ locally and rebuild on changes")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()

    build()
    if args.serve:
        serve(args.port)