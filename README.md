# digitra.com — shutdown notice

Static site for https://digitra.com, hosted on Cloudflare Pages. It holds one page: the notice
that Digitra.com has ended its operations, in Portuguese (default) and English.

The previous Gatsby site was mirrored into this repo first (see the first commits and
`scripts/`), then replaced by this single page.

## Layout

```
public/                 # deploy this directory as-is
  index.html            # the notice (pt + en, self-contained CSS/JS)
  404.html              # same page, served by Pages for unknown paths
  _redirects            # every URL of the old site -> / (301)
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
# open http://localhost:8000  (redirects in _redirects only apply on Cloudflare Pages)
```

## Deploy to Cloudflare Pages

```sh
npx wrangler pages deploy public --project-name digitra-website
```

Or connect the git repo in the Pages dashboard with no build command and output directory `public`.
