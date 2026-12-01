"""Album tile helper: find albums, register them, and make print sheets.

    python album_tiles.py search "Little Simz" "Lotus"
    python album_tiles.py add --album lotus 1794880972 https://open.spotify.com/album/0ofd...
    python album_tiles.py sheet lotus hope            # one PDF with only these covers
    python album_tiles.py sheet --all --sizes 70      # everything, 70 mm only

Uses only the Python standard library. PDFs are made with Edge or Chrome.
"""
import argparse
import datetime
import html
import json
import re
import subprocess
import sys
import urllib.parse
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
ALBUMS = REPO / "albums.json"
COVERS = REPO / "covers"      # not committed
PRINT = REPO / "print"        # not committed
BASE_URL = "https://emielgroen.github.io/music-player/"
COUNTRY = "NL"

# Tile geometry, must match model/album_tile.scad.
SIDE_WALL, FRAME = 2.0, 3.4
SIZES = [70, 90]

BROWSERS = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
]


def itunes(endpoint, **params):
    url = f"https://itunes.apple.com/{endpoint}?" + urllib.parse.urlencode({"country": COUNTRY, **params})
    with urllib.request.urlopen(url, timeout=30) as r:
        return json.load(r)["results"]


def words(text):
    return re.findall(r"[a-z0-9]+", text.lower())


def load():
    return json.loads(ALBUMS.read_text(encoding="utf-8"))


def save(albums):
    ALBUMS.write_text(json.dumps(albums, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


# ---------- search ----------
def cmd_search(args):
    """Apple's album search misses albums and alternative releases, so also scan the artist's catalogue."""
    found = [r for r in itunes("search", entity="album", limit=15, term=f"{args.artist} {args.title}")
             if words(args.artist)[0] in words(r["artistName"])]
    artists = itunes("search", entity="musicArtist", limit=5, term=args.artist)
    exact = [a for a in artists if a["artistName"].lower() == args.artist.lower()] or artists[:1]
    for artist in exact:
        catalogue = itunes("lookup", entity="album", limit=200, id=artist["artistId"])
        found += [r for r in catalogue if r.get("wrapperType") == "collection"
                  and set(words(args.title)) <= set(words(r["collectionName"]))]
    seen = set()
    for r in found:
        if r["collectionId"] in seen:
            continue
        seen.add(r["collectionId"])
        print(f'{r["collectionId"]} | {r["artistName"]} | {r["collectionName"]} | '
              f'{r["releaseDate"][:10]} | {r["trackCount"]} tracks')
    if not seen:
        print("No albums found.")


# ---------- add ----------
def download_cover(album):
    COVERS.mkdir(exist_ok=True)
    urllib.request.urlretrieve(album["artwork"], COVERS / f'{album["slug"]}.jpg')


def cmd_add(args):
    albums = load()
    for slug, apple_id, spotify in args.album:
        if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", slug) or len(slug) > 30:
            sys.exit(f"Bad slug '{slug}': use lowercase letters, digits and hyphens, at most 30 characters.")
        spotify = spotify.split("?")[0]
        if not spotify.startswith("https://open.spotify.com/album/"):
            sys.exit(f"Bad Spotify link for '{slug}': it must start with https://open.spotify.com/album/")
        info = itunes("lookup", id=apple_id)
        if not info:
            sys.exit(f"No Apple Music album with id {apple_id}.")
        info = info[0]
        album = {
            "slug": slug,
            "appleId": int(apple_id),
            "title": info["collectionName"],
            "artist": info["artistName"],
            "apple": info["collectionViewUrl"].split("?")[0],
            "spotify": spotify,
            "artwork": info["artworkUrl100"].replace("100x100bb", "1200x1200bb"),
        }
        existing = next((i for i, a in enumerate(albums) if a["slug"] == slug), None)
        if existing is None:
            albums.append(album)
        else:
            albums[existing] = album
        download_cover(album)
        state = "added" if existing is None else "updated"
        print(f'{state}: {album["artist"]} - {album["title"]}')
        print(f'  tag link: {BASE_URL}?a={slug}')
    save(albums)


# ---------- sheet ----------
def paper(tile):
    """Paper size for a tile: the width tucks under the side lips."""
    return round(tile - 2 * SIDE_WALL - 0.4, 1), round(tile - 2 * FRAME - 0.3, 1)


def figures(albums, sizes):
    out = []
    for tile in sizes:      # grouped by size so rows pack tightly
        w, h = paper(tile)
        for a in albums:
            src = (COVERS / f'{a["slug"]}.jpg').as_uri()
            out.append(
                f'<figure style="width:{w}mm"><img src="{src}" style="width:{w}mm;height:{h}mm">'
                f'<figcaption>{html.escape(a["artist"])} – {html.escape(a["title"])} · '
                f'{a["slug"]} · {tile} mm ({w} × {h})</figcaption></figure>'
            )
    return "".join(out)


def cmd_sheet(args):
    albums = load()
    if args.all:
        chosen = albums
    else:
        by_slug = {a["slug"]: a for a in albums}
        missing = [s for s in args.slugs if s not in by_slug]
        if missing or not args.slugs:
            sys.exit(f"Unknown or missing slugs: {', '.join(missing) or '(none given)'}. Known: {', '.join(by_slug)}")
        chosen = [by_slug[s] for s in args.slugs]
    for a in chosen:
        if not (COVERS / f'{a["slug"]}.jpg').exists():
            download_cover(a)

    groups = [[a] for a in chosen] if args.per_album else [chosen]
    body = "".join(f'<section>{figures(g, args.sizes)}</section>' for g in groups)
    doc = f"""<!doctype html><meta charset="utf-8"><title>Album covers</title>
<style>
@page {{ size: A4 landscape; margin: 8mm }}
* {{ box-sizing: border-box; -webkit-print-color-adjust: exact; print-color-adjust: exact }}
body {{ margin: 0; font: 7pt Arial, sans-serif; color: #444 }}
header {{ height: 7mm; display: flex; align-items: center; gap: 3mm }}
.bar {{ display: inline-block; width: 100mm; height: 1.5mm; background: #000 }}
section {{ display: flex; flex-wrap: wrap; gap: 5mm 6mm; align-items: flex-start }}
section + section {{ break-before: page }}
figure {{ margin: 0; break-inside: avoid }}
img {{ display: block; object-fit: cover; outline: 0.1mm solid #999 }}
figcaption {{ height: 5mm; line-height: 5mm; white-space: nowrap; overflow: hidden }}
</style>
<header>Cut on the grey line · print at 100% ("actual size"), the bar must measure 100 mm <span class="bar"></span></header>
{body}"""

    PRINT.mkdir(exist_ok=True)
    name = args.name or "{}_{}{}".format(
        datetime.date.today().isoformat(),
        "all" if args.all else chosen[0]["slug"],
        f"+{len(chosen) - 1}" if len(chosen) > 1 and not args.all else "",
    )
    page, pdf = PRINT / f"{name}.html", PRINT / f"{name}.pdf"
    page.write_text(doc, encoding="utf-8")
    browser = next((b for b in BROWSERS if Path(b).exists()), None)
    if not browser:
        sys.exit(f"No Edge or Chrome found. Open {page} in a browser and print it to PDF at 100%.")
    subprocess.run([browser, "--headless", "--disable-gpu", "--no-pdf-header-footer",
                    f"--print-to-pdf={pdf}", page.as_uri()], check=True, capture_output=True)
    page.unlink()
    print(f"{pdf}  ({len(chosen)} album(s), sizes {', '.join(map(str, args.sizes))} mm)")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("search", help="find an album on Apple Music")
    s.add_argument("artist")
    s.add_argument("title")
    s.set_defaults(func=cmd_search)

    a = sub.add_parser("add", help="register albums and download their covers")
    a.add_argument("--album", nargs=3, action="append", required=True,
                   metavar=("SLUG", "APPLE_ID", "SPOTIFY_URL"))
    a.set_defaults(func=cmd_add)

    sh = sub.add_parser("sheet", help="make a print PDF for some albums")
    sh.add_argument("slugs", nargs="*")
    sh.add_argument("--all", action="store_true", help="every album in the collection")
    sh.add_argument("--sizes", nargs="+", type=int, default=SIZES, help="tile sizes in mm (default: 70 90)")
    sh.add_argument("--per-album", action="store_true", help="start a new page for each album")
    sh.add_argument("--name", help="file name without extension")
    sh.set_defaults(func=cmd_sheet)

    args = p.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
