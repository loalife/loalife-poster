#!/usr/bin/env python3
"""Build index.html: run esbuild, then inject the bundle as a single inline <script>.

Safety (2026-12-30 audit fix): this script used to only inject whatever
app.bundle.js already existed, so forgetting the esbuild step silently shipped
a stale bundle while printing "rebuilt". Now it runs esbuild itself and stops
on failure. Set LOALIFE_SKIP_ESBUILD=1 to skip esbuild (e.g. no node_modules);
in that case the bundle must be newer than every source file or the build
aborts instead of shipping something stale.

Robust against the bundle containing literal "<script>" substrings (esbuild
escapes the closing tag as "<\\/script>" but leaves "<script>" unescaped inside
string literals). We anchor on the <div id="root"></div> marker instead of
searching for <script> tags, so re-running never duplicates the bundle.
"""
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "build-src")
HTML = os.path.join(ROOT, "index.html")
BUNDLE = os.path.join(SRC, "app.bundle.js")
ESBUILD = os.path.join(SRC, "node_modules", ".bin", "esbuild")
SOURCES = [os.path.join(SRC, f) for f in ("app.jsx", "schema.js", "firebase.js", "messages.js")]
MARKER = '<div id="root"></div>'


def run_esbuild():
    if not os.path.exists(ESBUILD):
        sys.exit(
            f"ERROR: esbuild not found at {ESBUILD}\n"
            "Run `npm install` in build-src/ first, or set "
            "LOALIFE_SKIP_ESBUILD=1 to inject the existing bundle "
            "(only allowed when it is newer than the sources)."
        )
    cmd = [
        ESBUILD, "app.jsx",
        "--bundle", "--format=iife", "--minify", "--jsx=automatic", "--charset=utf8",
        "--outfile=app.bundle.js",
    ]
    print("running:", " ".join(cmd))
    result = subprocess.run(cmd, cwd=SRC)
    if result.returncode != 0:
        sys.exit(f"ERROR: esbuild failed (exit {result.returncode}); index.html not touched.")


def check_bundle_fresh():
    if not os.path.exists(BUNDLE):
        sys.exit("ERROR: app.bundle.js does not exist; run without LOALIFE_SKIP_ESBUILD.")
    bundle_mtime = os.path.getmtime(BUNDLE)
    stale = [s for s in SOURCES if os.path.exists(s) and os.path.getmtime(s) > bundle_mtime]
    if stale:
        names = ", ".join(os.path.basename(s) for s in stale)
        sys.exit(
            f"ERROR: app.bundle.js is older than {names}. "
            "Refusing to ship a stale bundle. Re-run without LOALIFE_SKIP_ESBUILD."
        )


def main():
    if os.environ.get("LOALIFE_SKIP_ESBUILD") == "1":
        print("LOALIFE_SKIP_ESBUILD=1: skipping esbuild, checking bundle freshness")
        check_bundle_fresh()
    else:
        run_esbuild()
        check_bundle_fresh()

    with open(BUNDLE, encoding="utf-8") as f:
        bundle = f.read()
    with open(HTML, encoding="utf-8") as f:
        html = f.read()

    idx = html.index(MARKER)
    head = html[:idx]  # head + styles (CSS lives here, preserved across builds)
    new_html = head + MARKER + "\n<script>" + bundle + "\n</script>\n</body>\n</html>\n"

    with open(HTML, "w", encoding="utf-8") as f:
        f.write(new_html)

    print(f"index.html rebuilt: 1 bundle ({len(bundle)} bytes)")


if __name__ == "__main__":
    main()
