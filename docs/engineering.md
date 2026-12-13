# How I built the Titanium profile

The [profile README](../README.md) pairs a short explanation of each project with a link to its implementation. The repository links follow the latest work. The code links point to specific revisions, so the reader can still inspect the examples after a refactor.

## Visual design

The **NE** cutout on the processor matches the wordmark in the top left. The drafting grid, dial graduations and cool metal surfaces carry through the four project covers. Each object represents a specific operation. The highlighted manual shows source retrieval, the copper book marks a recommendation, the dial represents a decision threshold and the links represent a database relationship. The dial is illustrative.

The cover, board and socket are separate 3D models. Blender renders each layer from the same orthographic camera with a transparent background. A compositor embeds those layers in an SVG and animates their separation. The camera stays fixed. This keeps the screw positions aligned and avoids downloading a video on every profile visit.

- **At runtime** GitHub displays Markdown, links, local images and a collapsible language table. All motion lives inside self-contained SVG images. No script or external image service runs in the README.
- **At 680 CSS pixels and below** a picture source switches to portrait lettering and a taller calendar. The project covers also have mobile compositions. The breakpoint follows the viewport.
- **With reduced motion** picture sources select static WebP hero images and separate static SVG calendars. The animated assets also have complete first frames. Project names, engineering descriptions, contact details and links use native text.
- **On either theme** the image background stays dark. GitHub controls the typography and contrast of the surrounding page. The project covers use the same palette in both themes.

## Activity data

[The generator](../scripts/activity.py) reads the accessible date cells and exact English tooltips in [the public contribution calendar](https://github.com/users/Nourelden-Elhakiem/contributions). It checks the sum against the heading before trimming any week padding to the most recent 365 days. The final day can be in progress. Activity covers GitHub contributions visible in the public calendar, including any anonymized counts GitHub makes visible. This is broader than a commit count.

One cell represents one day. Each strip of seven days runs from the back to the front. Time advances to the right. The mobile chart continues on a second row. Column height is linear relative to the largest daily count, highlighted in amber. A moving tick follows the dates. The profile supplies an accessible summary, exact [daily values](../data/activity.json) and a language table.

The repository count uses public repositories owned by this account, excluding forks and the profile itself. Each language is counted once per repository reporting a positive byte count through [GitHub's languages API](https://docs.github.com/en/rest/repos/repos#list-repository-languages). A repository can contain multiple languages. Notebook sizes include serialized output, so the displayed counts describe project coverage. They do not measure proficiency.

## Maintenance

1. Edit the introduction and project entries directly in the README. Preserve the two activity comments. Update project descriptions and code permalinks together.
2. Run the following commands from the repository root with Python 3.11 or newer. They use only the standard library.

```bash
python scripts/activity.py --check
python -m unittest discover -s tests -v
```

3. For a new snapshot run `python scripts/activity.py --refresh`. To redraw from saved values run `python scripts/activity.py`. The generator owns the JSON, four chart variants and the marked section of the README.
4. [Verify profile](../.github/workflows/verify.yml) runs offline checks on pushes and pull requests. [Refresh public activity](../.github/workflows/refresh.yml) runs on Mondays at 05:23 UTC and by manual dispatch on the default branch. It uses the built-in GitHub token for API reads and the generated commit. No personal token is required. Only the scheduled or manually dispatched workflow has write access.
5. The calendar HTML can change. A missing heading, mismatched sum, stale snapshot, incomplete series or failed check stops publication. Inspect the Actions log, then update the parser and tests if needed. If branch rules prevent the bot from pushing, run the refresh locally and send the six generated files through the normal review process.

## Rebuilding the art

All display assets are committed. These steps are only for design edits. From a Python 3.12 virtual environment, install Blender 4.3 or later separately and ensure the Blender executable is on your path. The initial renders used Blender 4.3.2 and Cycles on CPU.

```bash
python -m pip install -r studio/requirements.txt
python -m playwright install chromium
blender -b -t 6 -P studio/metal.py -- lid board frame scada books loan market
python studio/draw.py
python studio/export.py
python -m unittest discover -s tests -v
```

- [Geometry and materials](../studio/metal.py) control the bevels, plate finishes, physical lighting, optics, books, dial and links. The ignored `studio/renders` folder holds intermediates. Set `SCALE` and `SAMPLES` for proof renders and restore the defaults for final art.
- [Composition](../studio/draw.py) sets the monogram, layouts, typography, registration marks, color accents and timing. It outlines the supplied DM Sans and DM Mono fonts for consistent rendering. The font licenses are included in [studio/type](../studio/type).
- [Export](../studio/export.py) renders the project art and reduced-motion hero stills with Chromium. Set `BROWSER` to a local Chromium executable to override Playwright's default. For optional MP4 proofs, install FFmpeg with libx264 and run `python studio/film.py`. Proofs stay outside the published assets.

For an image client that drops embedded SVG image data, replace the two identity SVG paths in the README with the corresponding WebP paths. This retains the same artwork without movement. The calendar is entirely vector-based.

The optional NE avatar can be reproduced with `python studio/mark.py` after installing the art dependencies. It writes SVG and PNG versions under `studio/renders/mark/`. Changing a GitHub avatar is independent of publishing a README.
