# Iron Frontier

A browser-based real-time strategy game with three factions, 2.5D cliffs and high ground, and a built-in map editor. It runs from one HTML file with no install.

## What It Does

- **Classic base-building RTS:** harvest ore, build a base, train infantry and vehicles, and destroy the enemy HQ. There are three factions (Meridian Accord, Iron Union, Jade Syndicate), each with its own units and perks.
- **Game modes:** Skirmish, Unit Draft, Supply Lines (ore must be trucked home), Co-op Roles, an AI Lieutenant you give orders in plain English, a War Season campaign, and a 10-player Battle Royale with a shrinking zone. Random map events can happen in any match: meteor strikes, storms, freezes, raids, quakes, supply crates and gold rushes.
- **2.5D terrain:** three height levels with cliffs, ramps, forests and cast shadows. High ground gives a real edge: units below it can't see up the cliff and do 25% less damage when firing uphill.
- **Map editor:** paint terrain, height, ramps, roads, ore and start positions with symmetry tools. It checks the map is fair and playable, and lets you test-play it instantly against the AI.
- **Pre-rendered 3D art and generated audio:** unit and building sprites are rendered in Blender, and all music and sound effects are generated from code. The adaptive soundtrack gets more intense as fighting picks up.

## How to Run It

You only need a web browser. Because the game loads its images and sounds from the `assets` folder, it has to be opened through a small local web server rather than by double-clicking the file.

1. **Download the code.** On this GitHub page, click the green **Code** button, then **Download ZIP**. Unzip it somewhere easy to find, such as your Desktop.
2. **Check that Python is installed.** Open a terminal (on Windows, search for "Command Prompt"; on Mac, open "Terminal") and type:
   ```
   python --version
   ```
   If you see a version number, you're set. If not, install Python from [python.org](https://www.python.org/downloads/). On Windows, tick **"Add Python to PATH"** during setup.
3. **Go to the game folder.** In the terminal, move into the unzipped folder, for example:
   ```
   cd Desktop/iron-frontier
   ```
4. **Start a local web server:**
   ```
   python -m http.server 8000
   ```
   (On some Macs, use `python3` instead of `python`.)
5. **Open the game.** In your browser, go to **http://localhost:8000**. Pick a faction, a map and a mode, then click **Start**.
6. **To stop**, go back to the terminal and press `Ctrl + C`.

**Controls:** left-click selects, right-click moves or attacks, and dragging draws a selection box. Move the mouse to a screen edge (or use the arrow keys, or middle-mouse drag) to scroll the map. Ctrl + a number key saves a control group, and pressing that number selects it again. The letters shown on the build buttons are hotkeys.

### Features That Need Claude.ai

The game is complete offline. A few extras use Claude.ai's artifact platform and only switch on when the game is hosted there. Elsewhere they simply don't appear:

- AI Lieutenant (natural-language orders), voice dictation and spoken callouts
- Online co-op
- War Season leaderboard
- Saving maps to an account and sharing them in Community Maps

Custom maps are still saved in your browser when you run the game locally.

### Optional: Run the Simulation Tests

The game can run headless (no graphics) in Node.js 18 or newer. These scripts play full AI-vs-AI matches to check balance and make sure every mode can finish:

```
node tests/modes.js        # runs every game mode to completion
node tests/custom.js       # converts maps to editor format and plays them
node tests/reach.js        # checks every start position can reach the others
node tests/sim.js index.html 0 accord union   # one match: map, faction A, faction B
```

### Optional: Rebuild the Art and Audio

You don't need this to play, because the finished assets are already in `assets/`.

- **Sprites:** `tools/blender/render_all.sh` renders every unit, building and prop with Blender's Python module (`bpy`) and packs them into WebP atlases. You'll need `pip install bpy pillow`.
- **Music and sound effects:** `tools/audio/music.py` and `tools/audio/sfx.py` generate everything into `build/audio/`. You'll need `pip install numpy scipy` and `ffmpeg` on your PATH. Copy the results into `assets/audio/` to use them.

## Built With

- **Languages:** JavaScript, HTML5 and CSS for the game, and Python for the asset tools
- **Browser APIs:** Canvas 2D (rendering), Web Audio API (positional sound and adaptive music), localStorage (saved maps and settings)
- **Asset pipeline:** Blender 5 (`bpy`) with the Cycles renderer for the 3D sprites, Pillow for packing atlases, NumPy and SciPy for audio synthesis, and FFmpeg for MP3 encoding
- **Testing:** Node.js for headless simulation, Playwright for browser screenshot checks during development
- **Optional platform:** Claude.ai artifact capabilities (shared database, real-time rooms, Claude for the AI Lieutenant, text-to-speech, dictation)
- No game engine and no runtime libraries: the whole game is a single `index.html`.

Built with [Claude](https://claude.ai) by Anthropic as an AI pair-programmer. I directed the design, features and art style, and Claude wrote most of the code, Blender scripts and audio synthesis.

## Screenshots

_Screenshots coming soon._

## License

MIT, see [LICENSE](LICENSE). Iron Frontier is an original game inspired by 1990s real-time strategy games. It is not affiliated with or endorsed by any game publisher.
