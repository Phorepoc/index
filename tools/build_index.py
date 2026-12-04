# Copyright The Phorepoc Authors
# SPDX-License-Identifier: Apache-2.0

"""build_index -- validate every listing and write the generated index (index.json) the download app reads.

    python3 tools/build_index.py [--out index.json] [--offline]

For each listings/<id>/listing.json: validate it against schema/listing.schema.json (and the folder rules: the id is
the folder's name, icon and screenshots exist), then resolve its approved releases on GitHub -- every release's
installable asset (the file name matching `source.asset`), its download URL, size and SHA-256 (downloaded once and
hashed here, so the app can check what it fetched). The store text comes from the item's own repo, written by its
authors: <source.text, default catalogue>/summary.txt and description.md at the newest approved release, or on the
default branch when that release predates them. --offline skips the GitHub part (validation only: what a pull
request check runs). GITHUB_TOKEN, when set, raises the API rate limit.

Output (sorted by id, stable):
  {"format": 1, "generated": "<UTC time>", "categories": [{"tag", "name", "count", "icon_url"}, ...] (vocabulary
   order, only tags with items), "banner": {"title", "text"}, "items": [{<the listing>, "summary": ..., "description":
   <Markdown>, "description_plain": <the same as plain text, for screens that draw no Markdown>, "icon_url": ...,
   "icon_svg_url": ... (SVG Tiny, only when the listing has icon-tiny.svg; older clients ignore it),
   "screenshot_urls": [...], "resolved": [{"tag", "published", "asset", "url", "size", "sha256"}, ...] (the approved
   release(s), as format 1 always had them), "versions": [{"tag", "published", "assets": [{"asset", "url", "size",
   "sha256", "uid"}]}, ...] (every approved release, newest first; older clients ignore it)}, ...]}. "uid" (on resolved and
   versions entries) is the SIS package UID, "0x%08x": the device finds the installed version in its SIS registry by it
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import re
import sys
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LISTINGS = os.path.join(ROOT, "listings")
SCHEMA = os.path.join(ROOT, "schema", "listing.schema.json")
BASE = os.environ.get("INDEX_BASE", "https://phorepoc.github.io/index")   # where publish.yml serves the site
# The host in lower case: publish.yml builds it from the owner's name ("Phorepoc"), and a phone that already holds a TLS
# session for phorepoc.github.io (the index itself) failed every icon download from Phorepoc.github.io
_scheme, _sep, _rest = BASE.partition("://")
_host, _slash, _path = _rest.partition("/")
BASE = _scheme + _sep + _host.lower() + _slash + _path


class Invalid(Exception):
    pass


def check(value, schema: dict, where: str) -> None:
    """the subset of JSON Schema the listing schema uses (no third-party module needed in CI or on a laptop)"""
    if "oneOf" in schema:
        errors = []
        for alt in schema["oneOf"]:
            try:
                check(value, alt, where)
                return
            except Invalid as e:
                errors.append(str(e))
        raise Invalid(f"{where}: matches none of the allowed forms ({'; '.join(errors)})")
    if "const" in schema and value != schema["const"]:
        raise Invalid(f"{where}: must be {schema['const']!r}")
    if "enum" in schema and value not in schema["enum"]:
        raise Invalid(f"{where}: {value!r} is not one of {schema['enum']}")
    t = schema.get("type")
    types = {"object": dict, "array": list, "string": str, "boolean": bool}
    if t and not isinstance(value, types[t]):
        raise Invalid(f"{where}: must be a {t}")
    if t == "string":
        if len(value) < schema.get("minLength", 0) or len(value) > schema.get("maxLength", 1 << 30):
            raise Invalid(f"{where}: length out of range")
        if "pattern" in schema and not re.search(schema["pattern"], value):
            raise Invalid(f"{where}: {value!r} does not match {schema['pattern']}")
        if schema.get("format") == "uri" and not re.match(r"^https?://", value):
            raise Invalid(f"{where}: not an http(s) URL")
    if t == "array":
        if len(value) < schema.get("minItems", 0):
            raise Invalid(f"{where}: needs at least {schema['minItems']} item(s)")
        if len(value) > schema.get("maxItems", 1 << 30):
            raise Invalid(f"{where}: at most {schema['maxItems']} item(s)")
        if schema.get("uniqueItems") and len({json.dumps(v, sort_keys=True) for v in value}) != len(value):
            raise Invalid(f"{where}: items must be unique")
        for i, item in enumerate(value):
            check(item, schema.get("items", {}), f"{where}[{i}]")
    if t == "object":
        for key in schema.get("required", []):
            if key not in value:
                raise Invalid(f"{where}: missing {key!r}")
        props = schema.get("properties", {})
        for key, item in value.items():
            if key not in props:
                if schema.get("additionalProperties") is False:
                    raise Invalid(f"{where}: unknown field {key!r}")
                continue
            check(item, props[key], f"{where}.{key}")


def load_listing(lid: str, schema: dict) -> dict:
    folder = os.path.join(LISTINGS, lid)
    path = os.path.join(folder, "listing.json")
    if not os.path.isfile(path):
        raise Invalid(f"{lid}: no listing.json")
    try:
        listing = json.load(open(path, encoding="utf-8"))
    except ValueError as e:
        raise Invalid(f"{lid}/listing.json: not JSON ({e})")
    check(listing, schema, lid)
    if listing["id"] != lid:
        raise Invalid(f"{lid}: id {listing['id']!r} must be the folder's name")
    for f in ([listing["icon"]] if "icon" in listing else []) + listing.get("screenshots", []):
        if "/" in f or "\\" in f or not os.path.isfile(os.path.join(folder, f)):
            raise Invalid(f"{lid}: {f!r} is not a file in the listing folder")
    return listing


def github(url: str):
    req = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json",
                                               "User-Agent": "phorepoc-index"})
    if os.environ.get("GITHUB_TOKEN"):
        req.add_header("Authorization", "Bearer " + os.environ["GITHUB_TOKEN"])
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r) if "api.github.com" in url else r.read()


def releases_all(repo: str) -> list:
    """every published (not draft, not pre-release) release of a repo, newest first (the API's order, all pages)"""
    out, page = [], 1
    while True:
        batch = github(f"https://api.github.com/repos/{repo}/releases?per_page=100&page={page}")
        out += [r for r in batch if not r.get("draft") and not r.get("prerelease")]
        if len(batch) < 100:
            return out
        page += 1


# SHA-256s already in the previous index.json, by (url, size): every older release's files are not downloaded again
HASHES: dict = {}


def load_hashes(path: str, offline: bool = False) -> None:
    """the previous index: the --out file when it exists (a local rerun), else the published one (publish.yml starts
    from an empty site/, so without it every run would download every release's files again)"""
    try:
        old = json.load(open(path, encoding="utf-8"))
    except (OSError, ValueError):
        if offline:
            return
        try:
            req = urllib.request.Request(f"{BASE}/index.json", headers={"User-Agent": "phorepoc-index"})
            with urllib.request.urlopen(req, timeout=60) as r:
                old = json.load(r)
        except (OSError, ValueError):
            return   # (no published index yet: every file is downloaded once)
    for item in old.get("items", []):
        entries = list(item.get("resolved", []))
        for v in item.get("versions", []):
            entries += v.get("assets", [])
        for e in entries:
            if "uid" in e:   # (an entry from before the uid was recorded is downloaded once more)
                HASHES[(e["url"], e["size"])] = (e["sha256"], e["uid"])


def asset_entry(a: dict) -> dict:
    key = (a["browser_download_url"], a.get("size"))
    if key in HASHES:
        size, (sha, uid) = a["size"], HASHES[key]
    else:
        data = github(a["browser_download_url"])
        size, sha, uid = len(data), hashlib.sha256(data).hexdigest(), sis_uid(data)
        HASHES[(a["browser_download_url"], size)] = (sha, uid)
    out = {"asset": a["name"], "url": a["browser_download_url"], "size": size, "sha256": sha}
    if uid:
        out["uid"] = uid
    return out


def sis_uid(data: bytes) -> str:
    """the package UID of a SIS file (its header's UID3, "0x%08x"), the key of the device's SIS registry, or "" when the
    file is no SIS (UID1 0x10201A7A)"""
    if len(data) < 16 or int.from_bytes(data[0:4], "little") != 0x10201A7A:
        return ""
    return "0x%08x" % int.from_bytes(data[8:12], "little")


def resolve(listing: dict) -> tuple[list, list]:
    """(resolved, versions). resolved = the approved release(s) as format 1 always had them ("latest" = only the newest
    release), one entry per matching asset -- what every Catalogue build reads. versions = EVERY approved release (for
    "latest": all published releases), newest first: [{"tag", "published", "assets": [{"asset", "url", "size",
    "sha256"}]}]; older clients ignore the unknown field. A release without a matching asset is skipped in versions."""
    repo = listing["source"]["repo"]
    pattern = re.compile(listing["source"].get("asset", r"\.sisx?$"))
    if listing["releases"] == "latest":
        latest = github(f"https://api.github.com/repos/{repo}/releases/latest")
        rels = [latest]
        try:
            every = releases_all(repo)
        except (urllib.error.HTTPError, ValueError):
            every = [latest]
        if not any(r.get("tag_name") == latest.get("tag_name") for r in every):
            every.insert(0, latest)
    else:
        rels = [github(f"https://api.github.com/repos/{repo}/releases/tags/{t}") for t in listing["releases"]]
        every = rels
    out = []
    for rel in rels:
        assets = [a for a in rel.get("assets", []) if pattern.search(a["name"])]
        if not assets:
            raise Invalid(f"{listing['id']}: release {rel.get('tag_name')} has no asset matching {pattern.pattern}")
        for a in assets:
            out.append({"tag": rel["tag_name"], "published": rel.get("published_at"), **asset_entry(a)})
    versions = []
    for rel in sorted(every, key=lambda r: r.get("published_at") or "", reverse=True):
        assets = [a for a in rel.get("assets", []) if pattern.search(a["name"])]
        if assets:
            versions.append({"tag": rel["tag_name"], "published": rel.get("published_at"),
                             "assets": [asset_entry(a) for a in assets]})
    return out, versions


def author_text(listing: dict, resolved: list) -> tuple[str, str]:
    """(summary, description) from the item's repo: at the newest approved release, else on the default branch"""
    repo = listing["source"]["repo"]
    folder = listing["source"].get("text", "catalogue")
    newest = max(resolved, key=lambda r: r.get("published") or "")["tag"]
    for ref in (newest, "HEAD"):
        try:
            summary = github(f"https://raw.githubusercontent.com/{repo}/{ref}/{folder}/summary.txt").decode("utf-8")
        except urllib.error.HTTPError as e:
            if e.code == 404:
                continue
            raise
        summary = " ".join(summary.split())
        if not summary or len(summary) > 140:
            raise Invalid(f"{listing['id']}: {repo} {folder}/summary.txt must be one line of 1-140 characters")
        try:
            description = github(f"https://raw.githubusercontent.com/{repo}/{ref}/{folder}/description.md").decode("utf-8")
        except urllib.error.HTTPError as e:
            if e.code != 404:
                raise
            description = ""
        return summary, description.strip() + "\n" if description.strip() else ""
    raise Invalid(f"{listing['id']}: {repo} has no {folder}/summary.txt (the store text its authors write)")


def plain(md: str) -> str:
    """the description as plain text: paragraphs on one line, quotes, links and code marks resolved"""
    paras, cur = [], []
    for line in md.splitlines() + [""]:
        line = line.strip()
        line = re.sub(r"^>\s?", "", line)
        if not line:
            if cur:
                paras.append(" ".join(cur))
            cur = []
            continue
        cur.append(line)
    out = []
    for p in paras:
        p = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", p)
        code = re.findall(r"`([^`]+)`", p)   # kept as written: no emphasis inside (record_start)
        p = re.sub(r"`[^`]+`", "\0", p)
        p = re.sub(r"(\*\*|\*)(\S(?:.*?\S)?)\1", r"\2", p)
        p = re.sub(r"(?<!\w)(__|_)(\S(?:.*?\S)?)\1(?!\w)", r"\2", p)
        p = re.sub("\0", lambda _m, it=iter(code): next(it), p)
        p = re.sub(r"^#+\s*", "", p)
        p = re.sub(r"^--\s+", "— ", p)
        out.append(p)
    return "\n\n".join(out)


NAMES = {"browser engine": "Browser engines", "library": "Libraries", "codec": "Codecs", "driver": "Drivers",
         "game": "Games", "theme": "Themes", "tool": "Tools", "media": "Media", "web": "Web", "graphics": "Graphics",
         "network": "Network", "security": "Security", "productivity": "Productivity", "developer": "Developer",
         "system": "System", "app": "Apps"}
BANNER = {"title": "Welcome to Catalogue", "text": "Apps, codecs, engines and tools for your Phorepoc phone, from open source."}


def categories(items: list, schema: dict) -> list:
    """the vocabulary tags (schema order) that have items: an item counts under each of its tags and under its category
    when that is also a vocabulary word; icon_url points at categories/<tag with dashes>.png"""
    vocab = schema["properties"]["tags"]["items"]["enum"]
    out = []
    for tag in vocab:
        n = sum(1 for i in items if tag in i.get("tags", []) or i.get("category") == tag)
        if n:
            out.append({"tag": tag, "name": NAMES.get(tag, tag.capitalize()), "count": n,
                        "icon_url": f"{BASE}/categories/{tag.replace(' ', '-')}.png"})
    # a listing category outside the tag vocabulary ("app") is a group on Catalogue's home page too: it gets its name
    # and icon here, or the page shows the bare word with an empty icon
    for cat in schema["properties"]["category"]["enum"]:
        if cat in vocab:
            continue
        n = sum(1 for i in items if i.get("category") == cat)
        if n:
            out.append({"tag": cat, "name": NAMES.get(cat, cat.capitalize()), "count": n,
                        "icon_url": f"{BASE}/categories/{cat}.png"})
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(ROOT, "index.json"))
    ap.add_argument("--offline", action="store_true")
    a = ap.parse_args()
    schema = json.load(open(SCHEMA, encoding="utf-8"))
    load_hashes(a.out, a.offline)
    items, errors = [], []
    for lid in sorted(os.listdir(LISTINGS)) if os.path.isdir(LISTINGS) else []:
        if not os.path.isdir(os.path.join(LISTINGS, lid)):
            continue
        try:
            item = load_listing(lid, schema)
            url = lambda f: f"{BASE}/listings/{lid}/{f}"   # noqa: E731
            if "icon" in item:
                item["icon_url"] = url(item["icon"])
            # the scalable icon, when the listing ships one: the device renders it at the row's size (icon_url stays,
            # for older clients and for listings whose logo exists only as a bitmap)
            if os.path.isfile(os.path.join(LISTINGS, lid, "icon-tiny.svg")):
                item["icon_svg_url"] = url("icon-tiny.svg")
            item["screenshot_urls"] = [url(f) for f in item.get("screenshots", [])]
            if not a.offline:
                try:
                    item["resolved"], item["versions"] = resolve(item)
                    item["summary"], description = author_text(item, item["resolved"])
                    if description:
                        item["description"] = description
                        item["description_plain"] = plain(description)
                except (Invalid, OSError) as e:
                    # one listing whose releases cannot be resolved (none yet, a deleted tag) does not take the
                    # whole index down: it is left out until it resolves again
                    print("WARNING", f"{lid}: left out: {e}")
                    continue
            items.append(item)
        except Invalid as e:
            errors.append(str(e))
        except OSError as e:
            errors.append(f"{lid}: {e}")
    # "requires" names other listings. Offline (the checks) an unknown id is an error; online a listing whose requirement
    # was left out (no release yet) is left out too, until it can be installed with everything it needs
    known = {lid for lid in os.listdir(LISTINGS) if os.path.isdir(os.path.join(LISTINGS, lid))} if os.path.isdir(LISTINGS) else set()
    for i in items:
        for r in i.get("requires", []):
            if r not in known:
                errors.append(f"{i['id']}: requires {r!r}, which is not a listing here")
    while True:
        ids = {i["id"] for i in items}
        drop = [i for i in items if any(r not in ids for r in i.get("requires", []))]
        if not drop:
            break
        for i in drop:
            print("WARNING", f"{i['id']}: left out: a listing it requires is not in the index")
            items.remove(i)
    for e in errors:
        print("ERROR", e)
    if errors:
        return 1
    if not a.offline:
        doc = {"format": 1, "generated": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
               "categories": categories(items, schema), "banner": BANNER, "items": items}
        with open(a.out, "w", encoding="utf-8", newline="\n") as f:
            json.dump(doc, f, indent=1, ensure_ascii=False)
            f.write("\n")
    print(f"build_index: {len(items)} listing(s) valid" + ("" if a.offline else f", written to {a.out}"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
