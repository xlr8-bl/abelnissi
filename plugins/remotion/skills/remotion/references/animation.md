# Animation patterns

Everything below is a pure function of `useCurrentFrame()`.

## Choosing between `interpolate` and `spring`

- **`interpolate`** when you know the exact start and end frames: fades, timed
  reveals, scroll positions, progress bars, anything that must land on a beat.
- **`spring`** when you want it to *feel* physical: pops, slides, bounces,
  anything reacting to an "event". A spring's duration is emergent — measure it
  with `measureSpring({fps, config})` if you need to lay out around it.

Combine them: springs are easiest to aim by remapping.

```tsx
const progress = spring({frame, fps, config: {damping: 200}}); // 0 → 1
const y = interpolate(progress, [0, 1], [60, 0]);              // 60px → 0
const opacity = interpolate(progress, [0, 1], [0, 1]);
```

## Spring configs

| Feel | Config |
|---|---|
| Smooth, no overshoot | `{damping: 200}` |
| Gentle settle | `{damping: 30, stiffness: 120}` |
| Snappy pop | `{damping: 12, stiffness: 200, mass: 0.6}` |
| Bouncy | `{damping: 8, mass: 1.2}` |
| Hard stop (no bounce, fast) | `{damping: 200, stiffness: 200}` |

Extra props: `delay` (frames before it starts), `durationInFrames` (stretch or
squash the spring to fit), `from`/`to`, `reverse`.

## Entrances and exits

Handle the exit explicitly — a clip that never leaves reads as a bug.

```tsx
const {fps, durationInFrames} = useVideoConfig();
const frame = useCurrentFrame();

const enter = spring({frame, fps, config: {damping: 200}});
const exit = spring({
  frame: frame - (durationInFrames - 20),   // start 20 frames before the end
  fps,
  config: {damping: 200},
});

const opacity = enter - exit;
const scale = interpolate(enter, [0, 1], [0.9, 1]);
```

Or with pure `interpolate`, using a four-point range for fade in *and* out:

```tsx
const opacity = interpolate(
  frame,
  [0, 15, durationInFrames - 15, durationInFrames],
  [0, 1, 1, 0],
  {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'},
);
```

## Staggering

Offset each item's frame. Negative frames are fine — springs and clamped
interpolations sit at their start value.

```tsx
{items.map((item, i) => {
  const p = spring({frame: frame - i * 4, fps, config: {damping: 200}});
  return (
    <div key={item.id} style={{opacity: p, transform: `translateY(${(1 - p) * 20}px)`}}>
      {item.label}
    </div>
  );
})}
```

Rule of thumb: 3–5 frames of stagger at 30fps. More than ~8 feels sluggish.

## Text reveal, word by word

```tsx
const words = text.split(' ');
const perWord = 3; // frames

<span>
  {words.map((w, i) => {
    const p = spring({frame: frame - i * perWord, fps, config: {damping: 200}});
    return (
      <span key={i} style={{display: 'inline-block', opacity: p, transform: `translateY(${(1 - p) * 12}px)`}}>
        {w}&nbsp;
      </span>
    );
  })}
</span>
```

`display: inline-block` is required — transforms do not apply to inline elements.

## Counting numbers

```tsx
const value = interpolate(frame, [0, 60], [0, 12500], {
  extrapolateLeft: 'clamp',
  extrapolateRight: 'clamp',
  easing: Easing.out(Easing.cubic),
});
<div>{Math.round(value).toLocaleString()}</div>
```

Use a tabular/monospace font (`fontVariantNumeric: 'tabular-nums'`) so digits
do not jitter as they change width.

## Camera moves (pan / zoom / Ken Burns)

Transform a wrapper, not each child.

```tsx
const zoom = interpolate(frame, [0, durationInFrames], [1, 1.12], {
  extrapolateLeft: 'clamp',
  extrapolateRight: 'clamp',
});
const panX = interpolate(frame, [0, durationInFrames], [0, -40], {extrapolateRight: 'clamp'});

<AbsoluteFill style={{transform: `scale(${zoom}) translateX(${panX}px)`, transformOrigin: 'center'}}>
  <Img src={staticFile('photo.jpg')} style={{width: '100%', height: '100%', objectFit: 'cover'}} />
</AbsoluteFill>
```

Scale slightly past 1 on the image so a pan never exposes an edge.

## Line drawing an SVG path

```tsx
import {evolvePath, getLength} from '@remotion/paths';

const d = 'M 0 100 C 100 0, 200 200, 300 100';
const progress = spring({frame, fps, config: {damping: 200}});
const {strokeDasharray, strokeDashoffset} = evolvePath(progress, d);

<svg viewBox="0 0 300 200"><path d={d} stroke="white" strokeWidth={4} fill="none"
  strokeDasharray={strokeDasharray} strokeDashoffset={strokeDashoffset} /></svg>
```

## Organic motion

```tsx
import {noise2D} from '@remotion/noise';
const drift = noise2D('seed-x', frame / 40, 0) * 12;   // smooth, deterministic wander
```

Use `noise2D` instead of `random()` when you want smooth wobble rather than
per-frame jitter — `random(frame)` changes discontinuously every frame and will
look like static.

## Easing cheat sheet

```tsx
Easing.out(Easing.cubic)     // default choice for entrances — fast then settle
Easing.in(Easing.cubic)      // exits
Easing.inOut(Easing.quad)    // symmetric moves
Easing.out(Easing.back())    // slight overshoot without a spring
Easing.bezier(0.25, 0.1, 0.25, 1)  // the CSS `ease` curve
Easing.elastic(1.2)          // springy, but frame-locked and predictable
```

## Timing intuition at 30fps

| Beat | Frames |
|---|---|
| Snap / UI tick | 5–8 |
| Standard entrance | 12–20 |
| Deliberate reveal | 25–35 |
| Scene transition | 15–25 |
| Readable title card | 60–90 (2–3s) |

A viewer needs roughly 0.3s per short word to read comfortably — size text slots
from the word count, not by eye.
