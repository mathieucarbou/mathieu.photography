# Mathieu Carbou Photography

Reusable static photography site built with the Hugo Gallery theme. Collection and gallery pages are generated from public Lightroom S3 Publisher manifests; gallery photographs stay in public object storage. Editorial articles live in Markdown, with their supporting images stored in each article's page bundle.

## Local preview

Install Hugo Extended, Dart Sass, and Python 3 (on macOS, `brew install sass/sass/sass`). Copy `.env.example` to `.env` and set `SITE_IMG_COLLECTIONS_URL` (catalog) and `SITE_IMG_BASE_URL` (public storage base). `SITE_URL` is an optional local override for canonical URLs; GitHub Actions gets the production URL from GitHub Pages. Then build and serve a local copy:

```sh
# First run only: copy the example and edit the URLs.
cp .env.example .env

source .env
python3 scripts/build.py --destination site
python3 -m http.server 8000 --directory site

```

Open `http://localhost:8000/` in your browser and stop the server with Ctrl+C. The build script invokes Hugo after downloading the catalog and gallery manifests into an isolated temporary working tree. A plain `hugo server` from the repository root will not include the generated galleries, because their temporary content is prepared by `scripts/build.py`.

## Publish photos from Lightroom

Use the [Lightroom S3 Publisher](https://mathieu.carbou.me/lightroom-s3-publisher/) to publish photo collections to any compatible object store with public URLs. This site reads the plugin's public `collections.json` index and each gallery manifest; it does not upload photos itself or require storage credentials. Configure the repository variables `SITE_IMG_COLLECTIONS_URL` (public index URL) and `SITE_IMG_BASE_URL` (public object origin). The workflow gets the published website URL from GitHub Pages automatically. `SITE_CNAME` is an optional hostname written into a `CNAME` file; it does not configure the GitHub Pages domain by itself. The workflow refreshes the generated site daily, or you can run **Build and publish website** manually after publishing new photos.

## Photo catalog

The build reads the nested `collections` tree, follows each gallery's `manifestKey` (or public `url`), and converts its `photos` and responsive `variants` into Hugo pages. Object keys such as `Photos/...` are taken from the manifests with their case preserved; `SITE_IMG_BASE_URL` is the public origin and does not include that key prefix. The site's generated `/photos/...` routes are separate from object storage keys. Pass `--catalog-url` and `--image-base-url`, or set `SITE_IMG_COLLECTIONS_URL` and `SITE_IMG_BASE_URL`. `--base-url` / `SITE_URL` are optional local overrides; the GitHub workflow reads the deployed base URL from GitHub Pages. The build script has no site-specific URL defaults.

The build requests the catalog and gallery manifests with `Cache-Control: no-cache`, then versions each gallery's thumbnail, display, original, and download URLs with a `d` query parameter. The value includes the manifest's HTTP `Last-Modified` and `ETag` validators when available, plus a content fingerprint so any manifest change produces new image URLs even if its headers are missing or have coarse timestamp precision. Signed photo URLs are left untouched so their signatures remain valid. The storage/CDN cache key must include query strings; a cache rule that ignores them disables this invalidation.

The Lightroom plugin's `small` variant (640 px) is used for gallery tiles. The lightbox prefers the largest available rendition up to 4K and falls back to the original. The public object storage is read-only from the site; no storage credentials belong in this repository or build workflow.

## Content and URLs

- `content/articles/` contains editorial articles in Markdown. Their page bundles hold any supporting article images, and their front matter keeps the legacy `/Articles/...` paths.
- `data/home.yaml` controls the home page's section heading and introduction. The hero cycles through up to 30 newest photographs without cropping them, then loops back to the first image. Previous and next arrows appear on hover (and remain available on touch screens); using them does not pause the carousel. The page lists four galleries ranked by the date of their newest photo, using capture date first and update/upload date only when capture date is missing. Cards are centered in a responsive grid. The header search matches collection, folder and gallery names only. The footer includes social links, copyright and a back-to-top button.
- The header menu contains Home, About, Articles and the complete photo hierarchy. Every folder expands to show its immediate children, down to galleries; folder and gallery links use different icons. The active path opens automatically, the current page is highlighted, and labels get smaller at deeper levels. The theme control cycles through system, light and dark modes and saves the selection in local storage.
- The About link opens in a new browser tab. The header's top-right controls appear in search, theme, display-size order. The display-size selector offers 25%, 50%, 100%, 150% and 200%, and remembers separate card and photo sizes in local storage. Square and landscape cover cards use a 150% width baseline; portrait cards keep the standard size. Footer social links include the configured website, Flickr and AstroBin profiles in that order.
- `/photos/` shows every non-empty item directly below each top-level collection, grouped under that collection's heading. Folder pages also show only their immediate non-empty folders and galleries. Cards keep their image proportions, wrap at responsive widths and are centered on every row.
- Gallery routes are generated as readable lowercase `/photos/...` paths from Lightroom collection hierarchy. They are intentionally independent of old SmugMug gallery URLs.
- Internal links pass through the site path helper so they also work when GitHub Pages serves the site below a repository path.
- Article pages retain their historical `/Articles/...` paths.

## Hosting

The site is deployed to GitHub Pages by `.github/workflows/website.yml` after pushes, on a daily schedule, or through manual dispatch. In the repository settings, set **Pages → Build and deployment → Source** to **GitHub Actions**. The workflow builds the site and publishes its artifact with the official Pages actions; deployment credentials for the image store are not needed. Public object storage is only the source for the catalog and photographs. Configure a custom domain under **Pages → Custom domain** and set its DNS records separately; GitHub's Actions publishing flow ignores the generated `CNAME` file. `SITE_CNAME` is retained as a generic build option for hosts that consume that file.
