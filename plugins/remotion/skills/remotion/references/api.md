# Remotion API reference

Everything here is Remotion 4.x. Keep `remotion` and every `@remotion/*`
package pinned to the **same** version.

## Hooks

| Hook | Returns |
|---|---|
| `useCurrentFrame()` | Current frame, 0-based. **Relative to the nearest enclosing `<Sequence>`**, not the composition. |
| `useVideoConfig()` | `{fps, durationInFrames, width, height, id, defaultProps, props}` |
| `useBufferState()` | `{delayPlayback()}` — pause the Player while buffering |
| `getRemotionEnvironment()` | `{isRendering, isPlayer, isStudio}` — branch preview vs. render |

`useVideoConfig().durationInFrames` is also sequence-local — inside a
`<Sequence durationInFrames={60}>` it reports `60`.

## Layout components (`remotion`)

| Component | Purpose |
|---|---|
| `<AbsoluteFill>` | `position:absolute; inset:0; display:flex; flex-direction:column`. The default building block; stack to composite. |
| `<Sequence from durationInFrames>` | Time-shift and time-limit children; resets the child frame clock to 0. |
| `<Series>` / `<Series.Sequence durationInFrames offset>` | Play children back-to-back without computing `from` by hand. |
| `<Freeze frame>` | Pin children to one frame. |
| `<Loop durationInFrames times>` | Repeat children. |
| `<Still>` | A `<Composition>` with `durationInFrames={1}`, for image output. |
| `<Folder name>` | Group compositions in the Studio sidebar. |

### `<Sequence>` props

`from` (default 0), `durationInFrames` (default `Infinity`), `name` (Studio
timeline label), `layout` (`"absolute-fill"` default, or `"none"` to render a
bare wrapper that does not position children), `premountFor` (mount N frames
early so videos/images are decoded and ready — fixes first-frame flashes),
`postmountFor`, `showInTimeline`, `style`, `className`.

## Media components

```tsx
import {Img, staticFile, OffthreadVideo, Video as CoreVideo, Audio as CoreAudio} from 'remotion';
import {Video, Audio} from '@remotion/media';   // preferred for new projects
import {Gif} from '@remotion/gif';
```

- **`@remotion/media`** — `<Video>` and `<Audio>`, the recommended tags. Shared
  props: `src`, `trimBefore`, `trimAfter`, `volume` (number or
  `(frame) => number`), `playbackRate`, `muted`, `loop`, `style`.
- **`<OffthreadVideo>`** (core `remotion`) — extracts frames with FFmpeg during
  render. The long-standing fallback if a specific file misbehaves in
  `@remotion/media`.
- **`<Img>`** — use instead of `<img>`; the renderer waits for it to decode.
- **`<Gif>`** (`@remotion/gif`) — animated GIFs; also exports `getGifDurationInSeconds()`.
- **`staticFile('x.png')`** — resolves a file in `public/`. Required; a raw
  relative path will not survive bundling. URL-encode nothing yourself.

`trimBefore`/`trimAfter` trim the **source clip**. `<Sequence from>` moves it on
the **timeline**. To show seconds 10–15 of a clip starting at frame 60:

```tsx
<Sequence from={60} durationInFrames={150}>
  <Video src={staticFile('clip.mp4')} trimBefore={300} trimAfter={450} />
</Sequence>
```

## Math and utility helpers (`remotion`)

| Helper | Notes |
|---|---|
| `interpolate(input, inputRange, outputRange, opts?)` | `opts`: `extrapolateLeft`/`extrapolateRight` (`'extend'` default, `'clamp'`, `'identity'`), `easing`. Ranges must be the same length and monotonically increasing. |
| `spring({frame, fps, config?, from?, to?, delay?, durationInFrames?, reverse?})` | `config`: `{damping, mass, stiffness, overshootClamping}`. |
| `measureSpring({fps, config})` | How many frames a spring needs to settle. |
| `Easing` | `Easing.linear/quad/cubic/sin/circle/exp/bounce/elastic/back/bezier`, wrapped with `Easing.in/out/inOut`. |
| `random(seed)` | Deterministic 0–1. `seed` is a string or number; `null` gives a per-render-stable random. |
| `interpolateColors(input, inputRange, [colorA, colorB])` | Interpolates hex/rgb/hsl strings. |
| `delayRender(label?)` / `continueRender(handle)` / `cancelRender(err)` | Async handshake — see below. |
| `prefetch(src)` | Preload a remote asset into memory. |
| `getStaticFiles()`, `watchStaticFile()` | Enumerate `public/` from the Studio. |

### Async work

The renderer will screenshot the frame the moment React settles unless you hold
it open:

```tsx
const [handle] = useState(() => delayRender('fetching data'));
const [data, setData] = useState(null);

useEffect(() => {
  fetch(url)
    .then((r) => r.json())
    .then((d) => {
      setData(d);
      continueRender(handle);
    })
    .catch((e) => cancelRender(e));
}, [handle]);
```

Default timeout is 30s; raise it with `--timeout` or `delayRenderTimeoutInMilliseconds`.
This work re-runs for **every frame** — prefer fetching once in
`calculateMetadata` and passing the result down as a prop.

## `<Composition>`

```tsx
<Composition
  id="MyComp"
  component={MyComp}
  durationInFrames={150}
  fps={30}
  width={1920}
  height={1080}
  defaultProps={{title: 'Hello'}}
  schema={mySchema}              // zod schema → typed, editable props in the Studio
  calculateMetadata={async ({props, defaultProps, abortSignal}) => ({
    durationInFrames: 300,       // any of duration/fps/width/height
    props: {...props, fetched},  // resolve async data once, not per frame
  })}
/>
```

`calculateMetadata` runs once before rendering, in the Studio, the CLI, Node and
Lambda alike. It is the right place for "how long should this be?" and for any
network fetch.

## Ecosystem packages

| Package | Use it for |
|---|---|
| `@remotion/transitions` | `TransitionSeries`, timings (`linearTiming`, `springTiming`), presentations (`fade`, `slide`, `wipe`, `flip`, `clockWipe`, `iris`, `none`) — each imported from its own subpath, e.g. `@remotion/transitions/fade`. |
| `@remotion/google-fonts` | `loadFont('Inter')` → `{fontFamily, waitUntilDone()}`. |
| `@remotion/fonts` | `loadFont({family, url, weight})` for self-hosted fonts in `public/`. |
| `@remotion/layout-utils` | `measureText({text, fontFamily, fontSize})` — fit text to a box, balance line breaks. |
| `@remotion/shapes` | `<Circle>`, `<Rect>`, `<Triangle>`, `<Star>`, `<Pie>`, `<Ellipse>`, `<Polygon>` + path-string makers. |
| `@remotion/paths` | `getLength`, `getPointAtLength`, `evolvePath` (line-draw animation), `warpPath`, `interpolatePath`. |
| `@remotion/noise` | `noise2D`, `noise3D`, `noise4D` — organic drift, seeded. |
| `@remotion/motion-blur` | `<Trail>`, `<CameraMotionBlur>`. |
| `@remotion/captions` | `parseSrt`, `serializeSrt`, `createTikTokStyleCaptions` for word-by-word subtitles. |
| `@remotion/install-whisper-cpp` | Local transcription → captions. |
| `@remotion/media-parser` | `parseMedia({src, fields})` — duration, dimensions, fps, codec, tracks. Runs in Node and the browser. |
| `@remotion/lottie` | `<Lottie animationData>` for After Effects exports. |
| `@remotion/three` | `<ThreeCanvas>`, `useVideoTexture` — react-three-fiber inside a frame-accurate render. |
| `@remotion/skia` | React Native Skia drawing. |
| `@remotion/animation-utils` | `makeTransform`, `translate`, `scale`, `rotate` — compose CSS transforms without string bugs. |
| `@remotion/zod-types` | `zColor`, `zTextarea` — richer Studio controls. |
| `@remotion/player` | `<Player>` / `<Thumbnail>` to embed a preview in a normal React app. |
| `@remotion/bundler`, `@remotion/renderer` | Programmatic rendering from Node. |
| `@remotion/lambda`, `@remotion/cloudrun` | Distributed cloud rendering. |

### `<Player>` sketch

```tsx
import {Player} from '@remotion/player';

<Player
  component={MyComp}
  inputProps={{title: 'Hi'}}
  durationInFrames={150}
  fps={30}
  compositionWidth={1920}
  compositionHeight={1080}
  style={{width: '100%'}}
  controls
  loop
/>
```

The Player is a *preview*, not a renderer — it never produces a file. Compose
the real output with the CLI, Node, or Lambda.

## `remotion.config.ts`

```ts
import {Config} from '@remotion/cli/config';

Config.setVideoImageFormat('jpeg');
Config.setConcurrency(4);
Config.setChromiumOpenGlRenderer('angle');
```

Read by the **CLI and Studio only**. `renderMedia()` and Lambda ignore it —
pass those options explicitly in code.
