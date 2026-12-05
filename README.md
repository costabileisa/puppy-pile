# Puppy Pile

A cozy merge game: drop round puppy plushies into a jar, and two of the same breed squish into the next size up. Can you make a Saint Bernard?

Open `index.html` in a browser to play (serve the folder so `sprites/` loads, e.g. `python3 -m http.server`).

## What's here

| Path | What it is |
| --- | --- |
| `index.html` | The whole game: physics (rolling pups), jar, music, light/dark mode |
| `sprites/` | Pup balls rendered in Blender, eyes open and blinking |
| `render_pups.py` | Blender script that renders the sprites from the face textures |
| `tex/` | Flat face textures and height maps the Blender script wraps onto spheres |
| `export.html` + `save_server.py` | Small local tool that exports the face textures from the page's SVG art |

## Re-rendering the pups

```bash
/Applications/Blender.app/Contents/MacOS/Blender -b -P render_pups.py -- tex sprites 512 - sym
```

The `sym` mode lights each ball evenly from the front, so the game can spin them as they roll; the game adds the soft shading on top.
