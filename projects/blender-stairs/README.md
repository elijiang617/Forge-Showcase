# Model stairs

**Wish:** "Make procedural stairs in Blender."

**Start it:** in this folder

```powershell
py make.py --height 2.7 --width 1.2
```

It writes `out/stairs.blend`, two pictures and `facts.json` with the measured sizes. Blender must be installed. It runs without a window, with factory settings, and touches none of your scenes.

| Choice | Meaning | Usual |
|---|---|---|
| `--height` | Whole height. Steps and rise follow from it | - |
| `--steps`, `--rise` | Instead of the height | 14, 0.18 m |
| `--tread` | Depth of a step | 0.28 m |
| `--width` | Width | 1.1 m |
| `--treads-color`, `--body-color`, `--floor-color` | Colors, such as `#c08040` | oak, stone, light gray |
| `--rough`, `--grain` | Treads: 0 is shiny, 1 is dull, and how strong the wood grain is | 0.42, 0.55 |
| `--lens`, `--turn`, `--distance` | Camera: millimeters, degrees around the stairs, how far away | 50, 0, 1 |
| `--light`, `--light-turn`, `--sky` | Lamps: how bright, degrees around the stairs. Light from all sides | 1, 0, 0.55 |
| `--samples`, `--size` | Quality and width of the pictures | 48, 960 |
| `--no-render` | No pictures | - |

## How it is made

| File | Holds |
|---|---|
| `stairs.py` | The shape as numbers, without Blender |
| `build.py` | Objects, materials, light and camera, inside Blender |
| `make.py` | Finds Blender and starts it safely |

- **Good at:** every solid is closed, and its volume is checked by a second way of counting. Sizes are read back from Blender and compared. A second run replaces the first one and leaves nothing behind.
- **Limits:** straight stairs only, no railing. The advice about comfort is a rule of thumb and no building code.
- **Tests:** `py -m unittest tests.test_shape tests.test_blender`. Result: [test report](TEST_REPORT.md).

## Where it comes from

Codex wrote the specification, and Claude Code built from it in a development session. **It is not a build that Forge ran.** It is not in the idea list. Blender's own [Python documentation](https://docs.blender.org/api/current/) was the reference. No code was copied.

**Next:** a railing, and a landing in the middle.
