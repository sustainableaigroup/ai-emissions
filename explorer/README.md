# Behind-the-Meter Gas Explorer

The public map of on-site gas plants at AI data centers, at <https://gas-explorer.sustainableaigroup.com/>. It is
built from the register in [`data/btm/`](../data/btm/) and the region tables in [`data/`](../data/), so a merged change
to either updates the site.

## Build

```sh
python explorer/build.py
python -m http.server 8000 -d explorer/dist   # then open http://localhost:8000
```

The build needs only Python. It runs `scripts/btm.py` and `scripts/regions.py check` first and stops if either fails.

| File | What it is |
|---|---|
| `template.html` | The page: layout, styles and script |
| `build.py` | Turns the register into the page's data |
| `labels.json` | Display names for cloud regions, map positions for open leads, and fleet notes |
| `map.json` | The base map, already drawn |
| `map/` | Redraws `map.json` with Node (`npm install && npm run build`). Only needed to change the map's area or shape |
| `gate.js` | The password page used until launch |
| `static/` | Fonts, background, icon, social image and response headers, copied as they are |

## When the Register Changes

- **New site:** it appears by itself. US, Canadian, Irish and UK sites go on the map. Sites elsewhere are only listed.
- **New open lead:** add its position to `labels.json`. Without one the build prints a warning and lists the lead with no
  marker.
- **New region in `regions.csv`:** add its display name to `labels.json`.
- **New grid zone:** add its name to `ZN` in `template.html`.
- **Next CAIEC version:** Vineland's corrections are already shown here but held back from the register (see
  [NEXT-VERSION.md](../NEXT-VERSION.md)). They drop out by themselves once the register has them. Then delete the "held
  changes" section of `build.py`.

`static/social.png` is a still image. Replace it if the map changes a lot.

## Hosting

Cloudflare Workers with static assets, set up in [`wrangler.jsonc`](../wrangler.jsonc). Connect the repository under
Workers & Pages with these settings:

| Setting | Value |
|---|---|
| Project name | `gas-explorer` (the same as in `wrangler.jsonc`) |
| Build command | leave empty, since `wrangler.jsonc` runs `build.py` |
| Deploy command | `npx wrangler deploy` |
| Build watch paths, include | `explorer/*`, `data/*`, `scripts/*`, `wrangler.jsonc` |
| Secret, before launch only | `SITE_PASSWORD` |
| Custom domain | `gas-explorer.sustainableaigroup.com` |

Workers only accept a custom domain when Cloudflare runs the domain's DNS. Until then the site is on its `workers.dev`
address.

## Launch

Until launch, `gate.js` asks every visitor for the password in `SITE_PASSWORD`. If the secret is missing, the site stays
closed. Changing the password signs everyone out.

To launch:

1. In `wrangler.jsonc`, delete `main`, `binding` and `run_worker_first`. Delete `gate.js`. Merging this makes the site
   public.
2. Delete the `SITE_PASSWORD` secret in Cloudflare.
3. Link the explorer from the repository's main README.

## License

[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), © 2026 Sustainable AI Group. The linked sources keep their
own terms. The fonts are under the SIL Open Font License 1.1 (see `static/fonts/`). Map shapes come from the US Census
Bureau and Natural Earth, which are in the public domain, through `us-atlas` and `world-atlas`.
