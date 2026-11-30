#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Check local Markdown images and HTML/CSS asset references."""
import re
import sys
from pathlib import Path
from urllib.parse import unquote, urlsplit
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent.parent
SKIP = {".git", "_site", ".jekyll-cache", "node_modules", "vendor"}
LIQUID = re.compile(r"\{\{\s*['\"]([^'\"]+)['\"]\s*\|[^}]*\}\}")
MD_IMAGE = re.compile(r"!\[[^\]]*\]\((.*?)\)", re.S)
HTML_TAG = re.compile(r"<(?:img|source|video|audio|script|link|image)\b[^>]*>", re.I | re.S)
ATTR = re.compile(r"\b(src|href|poster|srcset)\s*=\s*(['\"])(.*?)\2", re.I | re.S)
CSS_URL = re.compile(r"url\(\s*(['\"]?)(.*?)\1\s*\)", re.I | re.S)
errors = []
checked = 0

def clean_text(path):
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    out, fenced = [], False
    for line in lines:
        if line.lstrip().startswith(chr(96) * 3):
            fenced = not fenced
        elif not fenced:
            out.append(line)
    return "\n".join(out)

def resolve(raw, owner):
    value = raw.strip()
    m = LIQUID.search(value)
    if m:
        value = m.group(1)
    elif "{{" in value or "{%" in value:
        return None
    u = urlsplit(value.strip("'\""))
    if u.scheme or u.netloc or not u.path:
        return None
    p = unquote(u.path).replace("\\", "/")
    if p.startswith("/penpilot/"):
        p = p[len("/penpilot"):]
    target = ROOT / p.lstrip("/") if p.startswith("/") else owner.parent / p
    try:
        target.resolve().relative_to(ROOT.resolve())
    except (ValueError, OSError):
        return None
    return target

def check(raw, owner, line):
    global checked
    target = resolve(raw, owner)
    if target is None:
        return
    checked += 1
    if not target.is_file():
        errors.append(f"{owner.relative_to(ROOT)}:{line}: {raw} -> {target}")

def scan(path):
    text = clean_text(path)
    if path.suffix.lower() == ".md":
        for m in MD_IMAGE.finditer(text):
            raw = m.group(1).strip()
            if raw.startswith("{{"):
                check(raw, path, text.count("\n", 0, m.start()) + 1)
            else:
                check(raw.split()[0] if raw else "", path, text.count("\n", 0, m.start()) + 1)
    for tag in HTML_TAG.finditer(text):
        for a in ATTR.finditer(tag.group(0)):
            raw = a.group(3)
            line = text.count("\n", 0, tag.start()) + 1
            if a.group(1).lower() == "srcset":
                for item in raw.split(","):
                    if item.strip():
                        check(item.strip().split()[0], path, line)
            else:
                check(raw, path, line)
    if path.suffix.lower() in {".css", ".svg"}:
        for m in CSS_URL.finditer(text):
            check(m.group(2), path, text.count("\n", 0, m.start()) + 1)

def main():
    for p in ROOT.rglob("*"):
        if not p.is_file() or any(x in SKIP for x in p.parts):
            continue
        if p.suffix.lower() in {".md", ".html", ".css", ".svg"}:
            scan(p)
        if p.suffix.lower() == ".svg":
            try:
                root = ET.parse(p).getroot()
                if root.tag.rsplit("}", 1)[-1].lower() != "svg":
                    errors.append(f"{p.relative_to(ROOT)}: root element is not svg")
                if not root.attrib.get("viewBox"):
                    errors.append(f"{p.relative_to(ROOT)}: SVG has no viewBox; responsive scaling may fail")
            except (ET.ParseError, OSError) as exc:
                errors.append(f"{p.relative_to(ROOT)}: invalid SVG XML: {exc}")
    print(f"Local asset references checked: {checked}; SVG files parsed: {sum(1 for p in ROOT.rglob('*.svg') if p.is_file() and not any(x in SKIP for x in p.parts))}; missing/invalid: {len(errors)}")
    for e in errors:
        print("ERROR:", e)
    return 1 if errors else 0

if __name__ == "__main__":
    sys.exit(main())
