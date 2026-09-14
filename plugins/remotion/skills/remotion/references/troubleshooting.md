# Troubleshooting

Start with `npx remotion render ... --log=verbose`. Then find the symptom below.

## Motion

| Symptom | Cause | Fix |
|---|---|---|
| Frozen in the render, animated in the Studio | CSS `transition` / `animation` / `@keyframes`, or a timer | Drive the value from `useCurrentFrame()`. The renderer seeks; it never plays. |
| Jitters / flickers every frame | `Math.random()`, `Date.now()`, or `random(frame)` | `random('stable-seed')`, or `noise2D` for smooth drift. |
| Element never appears | `<Sequence from>` is past `durationInFrames`, or the parent sequence is shorter than the child | Check the Studio timeline; `durationInFrames` must cover it. |
| Animation starts at the wrong time inside a `<Sequence>` | `useCurrentFrame()` is **sequence-local** and restarts at 0 | Animate against the local frame, or read the global frame outside the sequence and pass it down. |
| Transform has no effect on text | Transforms do not apply to inline elements | `display: inline-block`. |
| `interpolate` explodes past the range | Default `extrapolate` is `'extend'` | Add `extrapolateLeft: 'clamp', extrapolateRight: 'clamp'`. |
| `interpolate` throws | Ranges differ in length, or the input range is not increasing | Both arrays same length; input strictly ascending. |

## Assets

| Symptom | Cause | Fix |
|---|---|---|
| Image missing or half-drawn | Used `<img>`, so nothing waited for decode | `<Img>` from `remotion`. |
| Asset 404s only in the render | Bundler-relative path | Put it in `public/` and use `staticFile('x.png')`. |
| Wrong font, or text invisible | Font not loaded before the screenshot | `@remotion/google-fonts` and `await waitUntilDone()`, or `@remotion/fonts` `loadFont` for self-hosted. |
| First frame of a video flashes black | Decoder not warmed up | `premountFor` on the wrapping `<Sequence>`. |
| Video stutters or decodes wrong | Codec edge case | Try `<OffthreadVideo>` from `remotion` instead of `@remotion/media`, or re-encode the source. |
| Clip starts in the wrong place | Confusing source trim with timeline placement | `trimBefore`/`trimAfter` cut the clip; `<Sequence from>` positions it. |

## Audio

| Symptom | Cause | Fix |
|---|---|---|
| No audio in the output | `--muted`, `volume={0}`, or the `<Audio>` sits outside the visible frame range | Check the flag and that the tag is mounted for the frames you expect. |
| Audio continues past the visuals | `durationInFrames` is shorter than the track | Compute duration with `calculateMetadata` + `parseMedia`. |
| Cut off at the end | Composition ends before the track does | Same — derive the duration from the file. |
| Audio out of sync | `playbackRate` set on video but not audio, or a mismatched source fps | Keep rates aligned; check the source with `parseMedia`. |

## Render failures

| Symptom | Cause | Fix |
|---|---|---|
| `A delayRender() was called but not cleared` | Missing `continueRender(handle)` on some path | Call it in **both** the success and error branches; `cancelRender(err)` on failure. Label the handle to find it. |
| `Timed out after 30000ms` | Async work too slow, or a promise that never resolves | Raise `--timeout`, or move the work into `calculateMetadata` and pass the result as a prop. |
| Works locally, fails in CI/Docker | Missing Chrome or system libraries | `ensureBrowser()`, install the Linux dependencies, add `--gl=swangle`. |
| WebGL/canvas blank | GPU unavailable headless | `--gl=angle` or `--gl=swangle`. |
| Out of memory | Concurrency too high, or huge assets | Lower `--concurrency`, downscale sources, raise Lambda `memorySizeInMb`. |
| Cryptic version errors | Mixed `@remotion/*` versions | `npx remotion versions` — they must all be identical. |
| Option ignored by `renderMedia()` | `remotion.config.ts` is CLI-only | Pass the option explicitly in the Node call. |
| Lambda renders stale code | Site not redeployed | Redeploy the site after every code change; function only on version bumps. |

## Output quality

| Symptom | Fix |
|---|---|
| Blocky / banded | Lower `--crf` (try 15–18); use `--image-format=png` for flat colour and gradients. |
| Transparency lost | H.264 has no alpha. Use `--codec=vp8`/`vp9` + `--image-format=png` → `.webm`, or ProRes 4444. |
| Huge GIF | `--every-nth-frame=2`, drop the composition to 15–20 fps, reduce dimensions. |
| Soft text | Render at final resolution; avoid non-integer `scale`; snap positions to whole pixels. |

## Performance

- `--scale=0.5` and `--frames=0-60` while iterating; full quality only at the end.
- `npx remotion benchmark` to pick `--concurrency`.
- Fetch once in `calculateMetadata`, not per frame — component code runs for
  **every** frame.
- Prefer CSS/SVG over large images; prefer `<Img>` over background-image so the
  renderer can wait for it properly.
- Long video, tight deadline → Lambda, which splits the frame range across many
  concurrent functions.

## Sanity check when something is subtly off

Render three stills — `--frame=0`, the middle, and `durationInFrames - 1` — and
actually look at them. Preview/render mismatches show up there immediately and
cost seconds instead of a full render.
