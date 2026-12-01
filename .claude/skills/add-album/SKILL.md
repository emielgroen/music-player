---
name: add-album
description: Register one or more albums for the NFC album tiles - look up the Apple Music and Spotify links, add them to albums.json, download the covers, make a print sheet with only the new covers, and publish. Use when the user wants to add an album or a batch of albums to the tile collection, or wants a cover print sheet.
---

# Add albums to the tile collection

Each physical tile has an NFC tag pointing at `https://emielgroen.github.io/music-player/?a=<slug>`.
The page reads `albums.json` in this repo and opens the album in Spotify or Apple Music.
Adding an album means: find both links, register it, make the cover sheet, publish.

All commands run from the repo root with
`python .claude/skills/add-album/scripts/album_tiles.py <command>`.

## Steps

Handle a batch as a batch: do steps 1-3 for every album first, then one `add`, one `sheet`, one push.

### 1. Find the album on Apple Music

```
python .claude/skills/add-album/scripts/album_tiles.py search "<artist>" "<title>"
```

Each line is `appleId | artist | title | release date | track count`. Pick the full album, not a single
or a remix. If several releases fit (deluxe, alternative version, re-release) and the user's wording does
not settle it, ask which one they mean and say how the candidates differ.

### 2. Find the album on Spotify

There is no free lookup API, so use the built-in browser:

1. Open `https://open.spotify.com/search/<url-encoded artist and title>/albums`.
2. Results load slowly. Wait for them and read the album links with JavaScript:

   ```js
   for (let i = 0; i < 40 && !document.querySelector('a[href^="/album/"]'); i++)
     await new Promise(r => setTimeout(r, 500));
   [...document.querySelectorAll('a[href^="/album/"]')].slice(0, 5).map(a =>
     a.getAttribute('href') + ' | ' + (a.closest('[data-testid]')?.innerText || a.innerText).replace(/\n/g, ' / '))
   ```

3. Take the result whose title, artist and year match the Apple Music release from step 1.
   The link is `https://open.spotify.com/album/<id>`.

If the browser is unavailable or nothing matches, ask the user for the link (Spotify: Share > Copy link).
Never guess an album id.

### 3. Choose a slug

Short, lowercase, hyphens only, at most 30 characters, unique in `albums.json` (for example `lotus`,
`not-waving`). It is written to the NFC tag and printed under the cover, so do not change an existing one.

### 4. Register

```
python .claude/skills/add-album/scripts/album_tiles.py add \
  --album <slug> <appleId> <spotifyUrl> \
  --album <slug> <appleId> <spotifyUrl>
```

This fills in title, artist, links and artwork in `albums.json` and downloads each cover to `covers/`.

### 5. Make the print sheet

Only the new albums go on the sheet; never reprint the whole collection unless asked.

```
python .claude/skills/add-album/scripts/album_tiles.py sheet <slug> <slug> ...
```

- Default: one PDF for the whole batch, both tile sizes (70 and 90 mm), packed onto as few pages as fit.
- `--sizes 70` or `--sizes 90`: one size only. Both sizes stay the default until the user picks one.
- `--per-album`: a new page for each album, for when covers are printed or handed out separately.
- `--all`: every album in the collection, only when the user asks for a full reprint.

The PDF lands in `print/`. Tell the user to print at 100% ("actual size"); the black bar on the sheet
must measure 100 mm.

### 6. Publish

Commit and push `albums.json` to `main`. GitHub Pages updates about a minute later. `covers/` and
`print/` are ignored by git on purpose: do not commit them.

Check one new link, `https://emielgroen.github.io/music-player/?a=<slug>&choose`, shows the right album.

### 7. Report

Give the user, for each album: title and artist, the tag link to write to the NFC tag, and the path of
the print PDF. Mention any album where a version had to be guessed or a link could not be found.
