# logos

App icons for the services in `k2on/os`, as Icon Composer `.icon` bundles,
and **glassicon**, the renderer that turns them into images anywhere.

## Icons

`icons/<service>.icon`: one per service, drawn from scratch for what the
service does (VPN, photos, mail, …), not the logo of the software behind it.
`icons/make.py` writes all of them; edit a design there and run it again.

## glassicon

One renderer for Liquid Glass `.icon` bundles, written in Rust and run on
the CPU, so it needs no GPU, no macOS and no system libraries. The CLI and
the WebAssembly module are thin wrappers over the same `render` function
(they produce byte-identical PNGs).

```sh
cd glassicon
cargo run --release -- ../icons/mail.icon -o mail.png --size 1024 --appearance dark
```

Options: `--size N`, `--appearance light|dark|tinted`, `--no-mask` (the full
square canvas instead of the icon shape).

WebAssembly, for browsers, Node, Deno, Bun or any wasm host:

```sh
cargo build --release --lib --target wasm32-unknown-unknown
# target/wasm32-unknown-unknown/release/glassicon.wasm
```

```js
import { load } from "./js/glassicon.js";
const glassicon = await load(wasmBytes);
const png = glassicon.render({ "icon.json": json, "Assets/glyph.svg": svg }, { size: 512 });
```

The wasm exports are plain functions over linear memory (`src/wasm.rs`), so
hosts other than JavaScript can call them too.

### How it draws glass

Each glass shape gets a signed distance field and edge normals. The edge
bevels like a quarter circle, bending the backdrop most at the rim. The
backdrop is frosted by sampling a stack of blurred copies, with slight
red/blue dispersion. On top go a Gaussian drop shadow, specular bands lit
from the top left, a rim line, and the icon's own edge light. Layers can
take fills, opacities and blend modes, and appearance specializations
(light/dark/tinted) are resolved first.

### Grading the icons

Strictly, against Apple's own icons: the reference workflow also renders
the icons of Apple's apps on the macOS runner (`apple-benchmark`, kept a
day). `tools/grid.py` shuffles them with ours, unlabeled. Each icon is
graded 1–10 on: standing out in that grid, glyph geometry (weight, size,
optical centring), the glass material, colour, composition and depth,
craft, dark mode, legibility at 64px, and glassicon's render against
ictool's. An icon's grade is its lowest criterion; 10 means it can't be
picked out among Apple's.

### Calibration

Every amount the renderer picks itself lives in `src/params.rs`. These are
estimates. The `reference` workflow renders `icons/` with Apple's `ictool`
on a macOS runner and with glassicon on Linux, then uploads side-by-side
comparisons with a difference score (`tools/compare.py`). Tune
`params.rs` until the score drops.
