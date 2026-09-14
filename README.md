# abelnissi — Claude Code plugin marketplace

A personal [Claude Code](https://code.claude.com/docs) plugin marketplace.

## Plugins

| Plugin | What it does |
|---|---|
| **remotion** | Build, preview, and render videos programmatically with [Remotion](https://www.remotion.dev), the React framework for video. |

## Install

Run these once in Claude Code, on any machine:

```
/plugin marketplace add xlr8-bl/abelnissi
/plugin install remotion@abelnissi
```

The skill is then available in **every** project and session on that machine —
Claude loads it automatically whenever a task involves Remotion, or you can call
it explicitly with `/remotion`.

Pull down later updates with:

```
/plugin marketplace update abelnissi
```

### Alternative: install the skill directly

Skip the marketplace and drop the skill into your personal skills directory:

```bash
git clone https://github.com/xlr8-bl/abelnissi.git /tmp/abelnissi
mkdir -p ~/.claude/skills
cp -r /tmp/abelnissi/plugins/remotion/skills/remotion ~/.claude/skills/remotion
```

Restart Claude Code. Use `~/.claude/skills/` for "available everywhere" and a
project's `.claude/skills/` for one repo only.

### Claude apps (web, desktop, mobile)

Zip the skill folder and upload it under **Settings → Capabilities → Skills**:

```bash
cd plugins/remotion/skills && zip -r remotion-skill.zip remotion
```

## The remotion plugin

```
plugins/remotion/
├── .claude-plugin/plugin.json
└── skills/remotion/
    ├── SKILL.md                      # frame-purity rules, workflow, core API
    └── references/
        ├── api.md                    # components, hooks, helpers, ecosystem packages
        ├── animation.md              # interpolate/spring patterns and motion recipes
        ├── rendering.md              # CLI flags, Node APIs, Lambda, codecs
        └── troubleshooting.md        # symptom → cause → fix
```

`SKILL.md` is loaded when the skill triggers; the `references/` files are read
only when a task actually needs them.

Covers: scaffolding a project, the "every visual is a pure function of the
frame" rule that causes most Remotion bugs, `<Sequence>`/`<Series>`/
`<TransitionSeries>` timing, `interpolate()` and `spring()`, media and font
loading, dynamic duration via `calculateMetadata`, and rendering through the
CLI, the Node APIs, or Remotion Lambda. Written against Remotion 4.x.

## Adding another plugin

1. Create `plugins/<name>/.claude-plugin/plugin.json`.
2. Put skills in `plugins/<name>/skills/<skill-name>/SKILL.md`.
3. Add an entry to the `plugins` array in `.claude-plugin/marketplace.json`.
4. Commit, push, then `/plugin marketplace update abelnissi`.

## License

MIT
