# Rebuilding and checking Vein Mining

Use a disposable game directory and a fresh world for every run. The gameplay scenarios change game modes, seed test blocks, replace inventory, exercise protection hooks and sometimes change the world border. Never run them against an existing save or a public server.

## Build 0.1.0 from this checkout

Use [Marrow 0.3.26 and its matching SDK](https://github.com/MarrowMC/marrow/releases/tag/v0.3.26), Blood 0.0.26, a compatible Clang and LLD, Bash and Python 3.10 or newer. The test game is Minecraft Java Edition 26.4.1. Put the matching executables on your path. For a typical Linux installation, start in the repository root and run the following commands.

```bash
runtime="$HOME/.local/share/marrow/runtimes/0.3.26"
export PATH="$runtime/bin:$HOME/.blood/bin:$PATH"
export MARROW_SDK="$runtime/sdk"
export BLOOD_CC="$HOME/.local/bin/clang-blood"
export MARROW_LIB="$runtime/lib/libmarrow.so"
marrow --version
blood --version
work="$(mktemp -d)"
bash tools/blood.sh
python3 tools/package.py "$work/candidate"
```

Adjust the paths to your installation. The Blood script copies the required SDK packages into a temporary workspace, then runs check, lint and tests. The Python script validates the actual mod with strict wiring, sandbox, texture and animation checks. It verifies the `LICENSE` and `NOTICE` files, reruns the tests, uses `marrow pack --no-shrink` and checks the ZIP entries against source bytes. If `b3sum` is present, it independently checks both BLAKE3 hashes.

- `candidate/layers/` contains the editable code archive and hash-named data and assets ZIP.
- `candidate/summary.json` records file sizes, BLAKE3 and SHA-256 digests, test count and content identifiers.
- `candidate/unpacked/` contains the reassembled source used for the release-style build.
- `candidate/vein-mining.clot` is a local native test build for this platform. Do not distribute it as a community source layer.

The packager requires the code layer to contain root `content.mcnt` with precisely the enchantment `veinmining:vein_mining` and the binding `veinmining:activate`. It recompiles only the extracted layers with `--compile --release --no-export-content` and checks the same records again with `marrow inspect`.

## Modify a downloaded copy

Verify both downloads against the published sizes and digests before extracting them. In a fresh directory containing only the matching release pair, use a ZIP tool to extract both archives into the same empty folder. For example, with a compatible Linux toolchain already configured, run the following commands.

```bash
work="$(mktemp -d)"
mkdir "$work/mod"
unzip -q vein-mining-0.1.0.marrow -d "$work/mod"
unzip -q vein-mining-assets-*.zip -d "$work/mod"
cd "$work"
marrow check mod --blood --strict-wiring --sandbox
marrow fuse mod --mc 26.4.1 --compile --release --no-export-content --sandbox --check-sides -o original.clot
marrow inspect original.clot --content --json
```

Edit the Blood files and JSON in `mod/`. If you change the content declarations, remove the generated `mod/content.mcnt` before exporting them again. Use `marrow pack mod --no-shrink -o layers` and rebuild the new layers as above. Keep `LICENSE` and `NOTICE` in both the repository root and `mod/`. Use a separate local profile for the modified build. The repository also supplies test sources, a fixture and scripts omitted from the runtime archives.

## Reproduce the original observations

1. Obtain [the referenced Forge release](https://www.curseforge.com/minecraft/mc-mods/vein-mining/files/5481492) independently and verify the hash in [the comparison](behavior.md). Use Forge 47.4.10, Minecraft 1.20.1 and a fresh superflat world with cheats. Start once to generate the default configuration.
2. Make a flat stone floor at Y −61. Stand at `0.5 -60 0.5`, yaw 180 and pitch 0. Place a row of diamond ore at `0 -59 -3` through `7 -59 -3`. Hold a fresh diamond pickaxe. Use `/enchant @s veinmining:vein_mining 1` and switch to survival.
3. Read `/data get entity @s SelectedItem` and `/data get entity @s foodExhaustionLevel`. Mine the first block with the ordinary attack control, release immediately and read the same values again. Count missing blocks and sum the nearby dropped stacks, including stack counts. Record player XP and XP orbs separately. Do not use commands to remove the source block.
4. Repeat with new tools, crouching, creative mode, no enchantment, Silk Touch, Fortune III, Unbreaking III, a full inventory and nearly broken tools. Clear old drops between trials. Extend the row to 60, then test gaps, other ore families, and corner neighbors at `1 -58 -4` and `2 -58 -5`. Repeat with differently oriented oak logs, other species and stripped logs.
5. For configuration checks, close the instance before changing its own generated settings. Try a four-block limit with diagonals disabled, a deny list covering logs and diamond ore, and a base of 3 plus 4 per level. Bind a key and compare held and released states. Test a missing binding, a key press on an unenchanted item, and the optional notifications. Restore defaults between groups of tests.

On the Marrow build the same enchantment command works. For book acquisition on 26.4.1 use a normal book at the enchanting table, or create a controlled test book with `/give @s enchanted_book[stored_enchantments={"veinmining:vein_mining":1}]` and combine it with a fresh diamond pickaxe at an anvil.

## Reproduce the Marrow gameplay tests

### Local single-player game

On Linux you can run the core checks without Fleet. Use the environment from the build section, Java 25 on your path, a headless-capable graphics driver and a local Minecraft 26.4.1 installation. Set `MARROW_GAMES` to your Marrow games directory or `PRISM_ROOT` to your Prism data directory. The [local runner](../tests/local.sh) reads the game libraries, creates a disposable game directory under the requested output and checks both the driver report and the actual server markers in the retained log.

```bash
export MARROW_RUNTIME="$runtime"
for suite in behavior library table chunks; do
    bash tests/local.sh "$suite" "$work/candidate/vein-mining.clot" "$work/local-$suite"
done
```

### Fleet

The [Fleet runner](../tests/fleet.py) requires a configured Marrow Fleet installation and authorized test hosts with the specified runtime and game. Replace the labels below with your own. It accepts one suite at a time and refuses to reuse an output directory. Add `--generate-only` to inspect the emitted scenario and exact command without launching a game.

```bash
hosts="linux-a,linux-b,windows"
for suite in server behavior multiplayer; do
    python3 tests/fleet.py "$suite" --hosts "$hosts" \
        --mod "$work/candidate/unpacked" --output "$work/$suite"
    python3 tests/verify.py "$work/$suite"
done
```

When given the unpacked layers, Fleet builds for each target. To test the exact native artifact with content export disabled, use `--mod "$work/candidate/vein-mining.clot"` on a compatible Linux host. For `probe`, `acquisition` and `multiplayer`, use a directory so that the runner can fuse the independent test fixture alongside the mod. A prebuilt input for these three suites must already contain both mods.

| Suite | What it checks |
| --- | --- |
| `server` | Two clean JVM starts against the same world. A tool, a stored book enchantment and untouched test blocks survive a save and restart. The test holds one fixture chunk open on the empty server and releases it afterward. |
| `behavior` | Real survival and creative breaks, enchanting, diagonals, log axes, mixed ores, low-tier tools, loot, XP, hunger, durability, a full inventory and the 50-block default. |
| `multiplayer` | Two miners, an independent veto on the initial break and on a connecting ore, simultaneous use, separate wear, freeze, dimension change, disconnect and reconnect. |
| `online` | Two simultaneous miners in base mode. One binds K and disconnects with the key down. Checks separate controls, release on rejoin and the saved binding on a plain pickaxe. |
| `probe` | Tagged and untagged modded stones, distinct loot, a veto, an intervening log-state change, and a same-slot replacement by an identical tool. |
| `acquisition` | Seeded native enchanting-table pool rolls for pickaxes and books, tradeable and loot pools, low power and sword negatives. These are pool tests. See the chest and trading checks below for actual items. |
| `library` | A survival player opens a sealed chest with the vanilla stronghold library loot table and loot seed 42. Moves the mixed book to an anvil, applies it for two levels and mines eight ores for eight diamonds and eight wear. |
| `table` | Sixty real level-30 clicks using ordinary diamond pickaxes, 15 shelves and 180 lapis. Checks the charged levels, consumed lapis and at least one naturally rolled Vein Mining result. The player's enchanting seed is random. |
| `policy` | Crouching, face-only search, harvest tier, deny lists, equivalence groups, double hunger, optional tool destruction and a filled barrel. |
| `base` | A positive base, alternate activation, level scaling and exclusion of swords. |
| `speed` | Minimum speed versus harvestability, plus the ore-and-log preset. |
| `limits` | Border, Adventure permissions, spectator, overlevel, unbreakable tools and the 256-block ceiling on 272 connected ores. |
| `chunks` | A 240-block vein extends beyond the loaded world. Its last chunk stays unloaded through the break. The far ore is intact on a later visit. |
| `key` | Unbound, conflict, reset and rebind through real Options screens. A held key renews, release stops it and release inside a menu cannot leave it active. |
| `gallery` | Real two-level anvil application followed by a single survival dig. Requires all 17 ore cells gone, 17 wear, three iron neighbors intact and an unchanged stone border. |
| `anvil` | A native close-up using the game's own GUI scale 4 at 1920 × 1080. |

Use a Linux Fleet client for `base`, `key`, `policy`, `speed` and `limits`. These suites stage a config file, which the Windows single-player launcher currently clears. The separate `online` suite stages the config for a dedicated server and both clients.

The `chunks` scenario sets the view and simulation distances to five chunks and checks that the far chunk unloaded before the swing. A command supplies level V for this one test, so the budget exceeds the entire vein. The `multiplayer` scenario requires independent focus for each client. If a shared X11 display gives only one miner focus, use `--render software` on a compatible Linux host. The verifier accepts a failed Vulkan probe in this mode only when the log confirms no Vulkan devices and a successful OpenGL fallback.

The table, library and key scenarios use Fleet's default 1280 × 720 client at GUI scale 2. Run the library check with this mod alone. Changing the enchantment pool or loot table can change which book the seed generates. The gallery scenarios request a 1920 × 1080 multiplayer client. To check binding persistence manually, bind a key in the disposable profile, exit normally, restart the same profile and check Controls before resetting. Confirm the tooltip and optional action-bar instruction show the assigned key.

The verifier checks actual result files, completed steps, strict logs, startup and stop status, joins, server assertions and screenshot dimensions. Keep the working directory private. Only the reviewed gameplay images under [media](media) are intended for the public gallery.

### Check a real trade

On 26.4.1 without the experimental trade rebalance, trade with a fresh novice librarian. In a disposable test world, `/summon villager ~ ~ ~2 {NoAI:1b,VillagerData:{profession:"minecraft:librarian",level:1,type:"minecraft:plains"}}` creates one with no predefined offers. Interact to generate the offers. Check the enchanted book tooltip and repeat with new librarians as needed. Prices and the offered enchantment vary.

In the manual test a novice asked for five emeralds and one ordinary book. Buying one left 59 emeralds and 15 ordinary books from stacks of 64 and 16. The trader delivered a Vein Mining book. Applying that book to an ordinary diamond axe at the anvil and holding the rebound key cleared eight oak logs for eight wear. To reproduce the key input, use the [key configuration](../tests/config/key.bcfg) and assign a key first.

## Adversarial tests

The Blood tests include 256 deterministic comparisons against a separate connectivity search, malformed packets, missing chunk and data snapshots, negative coordinates, stale keys, ownership changes, denied branches, changing metadata and failed charges. The test fixture is separate from the production module. Its own deliberate world and hand changes verify that queued work is rejected when its assumptions change.

For an additional randomized runtime check, fuse the two test modules in a disposable directory. The fuzzer operates on the fixture's two registered blocks. The enchantment itself registers no blocks, so the player-break and payment checks above are essential.

```bash
python3 tests/fleet.py probe --generate-only --hosts linux-a \
    --mod "$work/candidate/unpacked" --output "$work/fixture"
(
    cd "$work/fixture"
    marrow check mods/probe --sandbox --blood --strict-wiring --check-textures --check-animations
    marrow fuse mods --compile --release --check-sides --sandbox --mc 26.4.1 -o test.clot
    marrow fuzz --clot test.clot --dll "$MARROW_LIB" --blocks vmprobe:crystal,vmprobe:matrix \
        --runs 200 --steps 200 --fault-rate 0.15 --seed 431611 --oracle no-dupe --json
)
```

## Permissions

The mod declares `WorldRead` to inspect world, player, inventory and component snapshots. `WorldWrite` queues attributed player breaks and optionally adds hunger. `Input`, `Hud` and `Assets` read the binding, show native text and resolve localized hints. `Net` carries the four-byte control preference to the server. It does not send block positions, items or permissions. The mod needs no filesystem, process, raw network, host, menu-write or input-write permissions.
