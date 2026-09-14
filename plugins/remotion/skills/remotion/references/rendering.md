# Rendering

Three ways out: the **CLI** (local, interactive), **Node APIs** (local,
programmatic — servers and CI), and **Lambda / Cloud Run** (distributed, fast,
for user-triggered renders at scale).

## CLI

```bash
npx remotion studio                                  # interactive preview + timeline
npx remotion compositions                            # list composition ids
npx remotion render MyComp out/video.mp4             # render (h264/mp4 by default)
npx remotion still MyComp out/frame.png --frame=60   # single frame
npx remotion benchmark MyComp                        # find a good --concurrency
npx remotion versions                                # confirm all packages match
```

If the output path is omitted, files land in `out/`. If the composition id is
omitted, the CLI prompts.

### Flags worth knowing

| Flag | Use |
|---|---|
| `--props='{"k":"v"}'` | Override `defaultProps`. Also accepts a path to a JSON file. |
| `--frames=0-90` / `--frames=42` | Render a slice — the fastest iteration loop. |
| `--scale=0.5` | Half-resolution draft. Enormous speedup. |
| `--codec=h264\|h265\|vp8\|vp9\|prores\|gif\|mp3\|aac\|wav` | Output format. |
| `--crf=18` | Quality; lower is better/bigger. h264 default 18, vp8/vp9 default 9. |
| `--image-format=jpeg\|png` | `png` is required for transparency, slower otherwise. |
| `--concurrency=4` | Parallel tabs. Roughly CPU cores; more is not always faster. |
| `--muted` / `--enforce-audio-track` | Drop audio / force a silent track to exist. |
| `--every-nth-frame=2` | GIF frame skipping. |
| `--log=verbose` | **First thing to try when a render fails or looks wrong.** |
| `--gl=angle\|swangle\|egl\|swiftshader` | Fix GPU/WebGL issues; `swangle` for headless servers. |
| `--timeout=60000` | Raise the `delayRender()` timeout (default 30s). |
| `--output-still-image-format` / `--jpeg-quality` | Still tuning. |

## Node API

```ts
import path from 'node:path';
import {bundle} from '@remotion/bundler';
import {selectComposition, renderMedia, renderStill, ensureBrowser} from '@remotion/renderer';

await ensureBrowser(); // downloads Chrome Headless Shell if missing — do this in CI

const serveUrl = await bundle({
  entryPoint: path.resolve('src/index.ts'),
});

const inputProps = {title: 'Ship it'};

const composition = await selectComposition({
  serveUrl,
  id: 'MyComp',
  inputProps,          // must be passed here too, so calculateMetadata sees it
});

await renderMedia({
  composition,
  serveUrl,
  codec: 'h264',
  outputLocation: 'out/video.mp4',
  inputProps,
  onProgress: ({progress}) => console.log(`${Math.round(progress * 100)}%`),
});

await renderStill({composition, serveUrl, output: 'out/thumb.png', frame: 60, inputProps});
```

Notes:

- `remotion.config.ts` is **not** read here. Every option must be explicit.
- Bundle once, render many times — `bundle()` is the slow part.
- Pass `inputProps` to *both* `selectComposition` and `renderMedia`, or
  `calculateMetadata` and the component will disagree.
- `renderMedia` also takes `crf`, `imageFormat`, `scale`, `concurrency`,
  `frameRange`, `muted`, `audioCodec`, `envVariables`, `chromiumOptions`,
  `timeoutInMilliseconds`, `onBrowserLog`.

## Lambda

One-time setup (IAM policy + credentials) is at
<https://www.remotion.dev/docs/lambda/setup>. Then:

```bash
npx remotion lambda functions deploy
npx remotion lambda sites create src/index.ts --site-name=my-video
npx remotion lambda render <serve-url> MyComp
npx remotion lambda policies validate
```

Programmatically:

```ts
import {bundle} from '@remotion/bundler';
import {
  deployFunction, deploySiteFromBundle, getOrCreateBucket,
  renderMediaOnLambda, getRenderProgress,
} from '@remotion/lambda';

const region = 'us-east-1';
const {functionName} = await deployFunction({
  region, timeoutInSeconds: 240, memorySizeInMb: 2048, createCloudWatchLogGroup: true,
});

const {bucketName} = await getOrCreateBucket({region});
const bundleDir = await bundle({entryPoint: 'src/index.ts'});
const {serveUrl} = await deploySiteFromBundle({bucketName, bundleDir, region, siteName: 'my-video'});

const {renderId} = await renderMediaOnLambda({
  region, functionName, serveUrl,
  composition: 'MyComp',
  inputProps: {title: 'Hi'},
  codec: 'h264',
});

// Poll until done — there is no callback.
for (;;) {
  const p = await getRenderProgress({renderId, bucketName, functionName, region});
  if (p.fatalErrorEncountered) throw new Error(p.errors[0]?.message);
  if (p.done) { console.log(p.outputFile); break; }
  await new Promise((r) => setTimeout(r, 1000));
}
```

Redeploy the **site** whenever the video code changes; redeploy the **function**
only when the Remotion version changes. Both must be on the same version.

`@remotion/cloudrun` is the GCP equivalent with a near-identical shape.

## Format recipes

| Goal | How |
|---|---|
| MP4 for the web | `--codec=h264 --crf=18` (default) |
| Transparent video | `--codec=vp8 --image-format=png`, output `.webm`. (Or ProRes 4444: `--codec=prores --prores-profile=4444`.) H.264 has no alpha channel. |
| GIF | `--codec=gif --every-nth-frame=2`, and set the composition to ~15–20 fps |
| Audio only | `--codec=mp3` (or `aac`, `wav`) |
| Thumbnail | `npx remotion still MyComp out/thumb.png --frame=N` |
| Image sequence | `--sequence` |
| Instagram / TikTok | 1080×1920 composition, `h264` |
| Lossless master | `--codec=prores --prores-profile=hq` |

## CI and containers

- Call `ensureBrowser()` (or let the first render download it) before rendering
  on a fresh machine.
- On headless Linux add `--gl=swangle`, and install the system libraries listed
  at <https://www.remotion.dev/docs/miscellaneous/linux-dependencies>. The docs
  also publish a ready-made Dockerfile.
- Cache `node_modules` **and** the Chrome Headless Shell download between runs.
- Renders are CPU-bound: `--concurrency` near the core count, `--scale` down for
  PR preview renders.
