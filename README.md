# digitra.com — shutdown notice

Static site for https://digitra.com, hosted on GitHub Pages. It holds one page: the notice
that Digitra.com has ended its operations, in Portuguese (default) and English.

The previous Gatsby site was mirrored into this repo first (see the first commits and
`scripts/`), then replaced by this single page.

## Layout

```
public/                 # deploy this directory as-is
  index.html            # the notice (pt + en, self-contained CSS/JS)
  404.html              # same page, served for unknown paths (old URLs now 404)
  pt/article/digitra-anuncia-encerramento-.../index.html
                        # old shutdown announcement -> / (client-side redirect)
  logo.svg, flags/, fonts/ (Poppins), icons/, favicon, manifest
  robots.txt, sitemap.xml
scripts/                # tools used to mirror the old Gatsby site (historical)
```

## Page behaviour

- **Language selector:** PT/EN. Default is Portuguese; the choice is kept in `localStorage`,
  and `?lang=en` / `?lang=pt` force a language.
- **Intercom:** the chat button loads the Intercom widget (`app_id` `qbfgdex2`) on first click,
  like the old site.
- **Analytics:** Google Analytics `G-P23GV22X63` is still loaded.
- No links in the header/footer; the only link is `mailto:support@digitra.com`.

## Preview locally

```sh
cd public && python3 -m http.server 8000
# open http://localhost:8000
```

## Deploy to GitHub Pages

`.github/workflows/pages.yml` publishes `public/` on every push to `main` (or run it by hand
from the Actions tab). In **Settings -> Pages**, the source must be **GitHub Actions**, and the
custom domain is set there too (a `CNAME` file is ignored by Actions deploys).

DNS: `CNAME` record for the custom domain -> `<org>.github.io`, DNS only (not proxied).
Tick **Enforce HTTPS** once GitHub has issued the certificate.
