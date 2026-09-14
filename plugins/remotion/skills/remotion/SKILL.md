---
name: remotion
description: Build, preview, and render videos programmatically with Remotion, the React framework for video. Use whenever the task involves Remotion, `npx remotion`, `create-video`, `registerRoot`, `<Composition>`, `useCurrentFrame`, `@remotion/player`, or Remotion Lambda — and whenever someone wants to generate, animate, or render a video, MP4, WebM, GIF, animated intro or outro, title card, lower third, subtitle or caption overlay, product demo, or a data-driven/templated video from code. Also use to debug video bugs such as flickering, stuttering, blank frames, missing fonts, silent audio, or "it looks right in the preview but wrong in the render".
---

# Remotion

Remotion renders video by mounting a React tree once per frame, seeking to that
frame, and screenshotting it. **Every visual is a pure function of the frame
number.** Almost every Remotion bug is a violation of that one rule.

Current major version: **Remotion 4.x** (`remotion@4.0.x`). All first-party
`@remotion/*` packages share the exact same version number — never mix them.

## The purity rule

The renderer seeks to frame 900, paints, then seeks to frame 12 and paints
again. Nothing is "playing". Anything that relies on wall-clock time or on
accumulated state across frames produces a frozen, flickering, or blank render
even when the Studio preview looks perfect.

| Never | Use instead |
|---|---|
| `Math.random()` | `random('seed')` from `remotion` |
| `Date.now()`, `new Date()` | derive from `useCurrentFrame()`, or pass as a prop |
| CSS `transition`, `animation`, `@keyframes` | `interpolate()` / `spring()` on the frame |
| `setTimeout`, `setInterval`, `requestAnimationFrame` | `useCurrentFrame()` |
| `useState` + `useEffect` to drive motion | compute the value from the frame |
| `<img>`, `<video>`, `<audio>` | `<Img>`, `<Video>`, `<Audio>` (Remotion waits for them) |
| `fetch()` in an effect with no handshake | `delayRender()` / `continueRender()` |
| `"./assets/logo.png"` | `staticFile('logo.png')` (file lives in `public/`) |

If a value cannot be derived from the frame, it must be resolved *before*
rendering — as a prop, or behind a `delayRender()` handle.

## Start a project

```bash
npx create-video@latest --yes --blank my-video   # blank template
cd my-video
npx remotion studio                              # preview at localhost:3000
```

Add Remotion to an existing React app instead with
`npm i remotion @remotion/cli` and create `src/index.ts` + `src/Root.tsx` by hand.

### Anatomy

```
my-video/
├─ public/              # assets reached via staticFile()
├─ remotion.config.ts   # CLI-only config (ignored by renderMedia()/Lambda)
└─ src/
   ├─ index.ts          # registerRoot(Root)
   ├─ Root.tsx          # every <Composition> lives here
   └─ MyComp.tsx        # the actual video
```

```ts
// src/index.ts
import {registerRoot} from 'remotion';
import {Root} from './Root';
registerRoot(Root);
```

```tsx
// src/Root.tsx
import {Composition} from 'remotion';
import {MyComp} from './MyComp';

export const Root: React.FC = () => (
  <Composition
    id="MyComp"              // the id you pass to `npx remotion render`
    component={MyComp}
    durationInFrames={150}   // 5s at 30fps — must be a whole number
    fps={30}
    width={1920}
    height={1080}
    defaultProps={{title: 'Hello'}}   // must match MyComp's props
  />
);
```

Defaults when unspecified: **30 fps, 1920×1080**. Vertical/social is 1080×1920.
Think in frames, not seconds: `seconds * fps`.

## Workflow

Work in this loop — do not write a whole video blind and render once at the end.

1. **Build** the composition.
2. **Typecheck**: `npx tsc --noEmit` (catches bad props and imports cheaply).
3. **Verify visually** — render single frames and actually look at them:
   ```bash
   npx remotion still MyComp out/f0.png   --frame=0
   npx remotion still MyComp out/f45.png  --frame=45
   npx remotion still MyComp out/last.png --frame=149
   ```
   Then open the PNGs with the Read tool. Check the first frame, the last frame,
   and the middle of every transition. A still is seconds; a full render is minutes.
4. **Render a slice** while iterating: `npx remotion render MyComp out/v.mp4 --frames=0-60`
5. **Render in full** only once the stills look right.

Tell the user to run `npx remotion studio` for an interactive timeline — it is
the fastest way for *them* to review, and it hot-reloads.

## Animation

Two primitives. Both take the frame and return a number.

```tsx
import {useCurrentFrame, useVideoConfig, interpolate, spring, Easing} from 'remotion';

const frame = useCurrentFrame();          // 0-based, relative to the enclosing Sequence
const {fps, durationInFrames, width, height} = useVideoConfig();

// Linear / eased ramp — ALWAYS clamp unless you want extrapolation.
const opacity = interpolate(frame, [0, 20], [0, 1], {
  extrapolateLeft: 'clamp',
  extrapolateRight: 'clamp',
  easing: Easing.out(Easing.cubic),
});

// Physical motion — needs fps. Goes 0 → 1.
const scale = spring({frame, fps, config: {damping: 200}});
```

`damping: 200` is the non-bouncy default; lower it (≈10–15) for overshoot.
Add `delay` to stagger, `durationInFrames` to force a spring to fit a slot.
Map a spring onto any range with `interpolate(scale, [0, 1], [0.8, 1])`.

Stagger a list by offsetting each item's frame: `spring({frame: frame - i * 4, fps})`.

See `references/animation.md` for easing curves, entrance/exit patterns,
staggering, camera moves, and `measureSpring()`.

## Timing

```tsx
import {AbsoluteFill, Sequence, Series} from 'remotion';
```

- **`<AbsoluteFill>`** — full-bleed absolutely-positioned layer. Stack them to
  composite; later children paint on top.
- **`<Sequence from={30} durationInFrames={60}>`** — shows children for frames
  30–89. **Inside, `useCurrentFrame()` restarts at 0**, so children animate with
  their own local clock. This is the main composition tool.
- **`<Series>`** — plays `<Series.Sequence durationInFrames={n}>` children
  back-to-back with no manual math. `offset={-8}` overlaps with the previous one.
- **`<TransitionSeries>`** from `@remotion/transitions` — same, with real
  transitions between segments:

```tsx
import {TransitionSeries, springTiming, linearTiming} from '@remotion/transitions';
import {fade} from '@remotion/transitions/fade';
import {slide} from '@remotion/transitions/slide';

<TransitionSeries>
  <TransitionSeries.Sequence durationInFrames={60}><Intro /></TransitionSeries.Sequence>
  <TransitionSeries.Transition timing={linearTiming({durationInFrames: 20})} presentation={fade()} />
  <TransitionSeries.Sequence durationInFrames={90}><Body /></TransitionSeries.Sequence>
  <TransitionSeries.Transition timing={springTiming({config: {damping: 200}})} presentation={slide()} />
  <TransitionSeries.Sequence durationInFrames={60}><Outro /></TransitionSeries.Sequence>
</TransitionSeries>
```

A `Transition` must sit *between* two `Sequence`s, and it **consumes** frames
from its neighbours — total duration is less than the sum of the segments.

## Media, text, and assets

```tsx
import {Img, staticFile} from 'remotion';
import {Video, Audio} from '@remotion/media';   // preferred for new projects

<Img src={staticFile('logo.png')} />
<Video src={staticFile('clip.mp4')} trimBefore={30} trimAfter={120} volume={0.5} />
<Audio src={staticFile('music.mp3')} volume={(f) => interpolate(f, [0, 30], [0, 1], {extrapolateRight: 'clamp'})} />
```

- Assets go in `public/` and are referenced with `staticFile('name.ext')`, or by
  remote HTTPS URL. Never use a bundler-relative path.
- `trimBefore` / `trimAfter` cut the source clip; `<Sequence from>` places it on
  the timeline. They are different axes — you usually need both.
- `volume` accepts a number or a `(frame) => number` function for fades.
- `<Video>`/`<Audio>` from `@remotion/media` are the recommended tags. The
  `remotion` package still exports `<OffthreadVideo>` and `<Video>`/`<Audio>` as
  a fallback if you hit a decoding issue with a specific file.
- **Fonts**: use `@remotion/google-fonts` (or `loadFont` from `@remotion/fonts`)
  and wait for the promise — an unloaded font renders as a fallback or as
  nothing, and it will differ between preview and render.

## Dynamic duration and typed props

To make the duration depend on the input (an audio file's length, a script's
word count), use `calculateMetadata` instead of hardcoding:

```tsx
<Composition
  id="Narrated"
  component={Narrated}
  fps={30}
  width={1920}
  height={1080}
  defaultProps={{src: staticFile('vo.mp3')}}
  calculateMetadata={async ({props}) => {
    const {slowDurationInSeconds} = await parseMedia({src: props.src, fields: {slowDurationInSeconds: true}});
    return {durationInFrames: Math.ceil(slowDurationInSeconds * 30)};
  }}
/>
```

(`parseMedia` comes from `@remotion/media-parser`.) Pair with a Zod `schema` to
get a typed, editable props form in the Studio.

## Rendering

```bash
npx remotion compositions                      # list ids
npx remotion render MyComp out/video.mp4       # default h264
npx remotion still MyComp out/thumb.png --frame=60
npx remotion render MyComp out/v.mp4 --props='{"title":"Ship it"}'
npx remotion render MyComp out/v.webm --codec=vp8   # transparency needs vp8/vp9 + alpha
```

Useful flags: `--frames=0-90`, `--scale=0.5` (fast drafts), `--crf` (quality,
lower = better), `--concurrency`, `--log=verbose` (first stop when a render
fails), `--gl=angle` (GPU/headless issues).

From Node, `bundle()` (`@remotion/bundler`) → `selectComposition()` →
`renderMedia()` (`@remotion/renderer`). On AWS Lambda,
`deployFunction()` → `deploySiteFromBundle()` → `renderMediaOnLambda()` →
poll `getRenderProgress()`. Full commands, options, and the Lambda setup path
are in `references/rendering.md`.

**Gotcha**: `remotion.config.ts` applies to the **CLI and Studio only**. The
Node and Lambda APIs ignore it — pass every option explicitly.

## Before you call it done

- [ ] No `Math.random`, `Date.now`, CSS `transition`/`animation`, or timer-driven state.
- [ ] Every `interpolate` clamps both ends unless extrapolation is intended.
- [ ] `durationInFrames` is a whole number and nothing is cut off at the end.
- [ ] Assets use `staticFile()`; images use `<Img>`; fonts are awaited.
- [ ] Async work is wrapped in `delayRender()` / `continueRender()`.
- [ ] Stills at the start, end, and each transition were rendered **and looked at**.
- [ ] All `remotion` / `@remotion/*` versions match exactly.

## References

Read these only when the task needs them.

- `references/api.md` — full API surface: components, hooks, helpers, and the
  ecosystem packages (shapes, paths, noise, captions, lottie, three, skia, player).
- `references/animation.md` — easing, entrances/exits, staggering, camera moves,
  text-reveal and number-counter recipes.
- `references/rendering.md` — CLI flags, Node APIs, Lambda, codecs, transparency,
  GIFs, stills, and CI rendering.
- `references/troubleshooting.md` — symptom → cause table for flicker, blank
  frames, missing fonts, silent audio, slow renders, and preview/render mismatch.
