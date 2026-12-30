# Vein Mining for Marrow

Enchant a pickaxe, axe, shovel or hoe with **Vein Mining**. Break an ore or log while standing to mine connected blocks of the same kind. **Crouch to break just one.** No key assignment is needed for the default controls.

![An enchanted pickaxe faces the hollow left by a diamond vein. The adjacent iron is intact.](docs/media/hollow.png)

One survival break clears the vein. The iron stays put.

<!-- release-gallery -->
[Download 0.1.0](https://github.com/FloorIsGround/marrow-vein-mining/releases/tag/v0.1.0) · Install on both client and server · [Release checks](release/README.md)

<!-- /release-gallery -->

## Getting started

This unofficial community port of [Vein Mining 1.5.0+1.20.1](https://www.curseforge.com/minecraft/mc-mods/vein-mining/files/5481492) by Illusive Soulworks targets **Minecraft Java Edition 26.4.1** and **Marrow 0.3.26**. Install the same version on the client and server. The mod has no external mod dependencies.

- Look for Vein Mining at an enchanting table, from a librarian or in a stronghold library chest. Apply an enchanted book at an anvil. A fresh diamond pickaxe and a plain Vein Mining book cost two levels to combine. There is one natural level.
- Use the right tool. Each extra block runs through normal mining, including tool wear, hunger, XP, Fortune and Silk Touch. A tool too weak for the ore can destroy the vein without yielding any drops.
- The default limit is **50 blocks**, including the one you break. Corners count. Stone and deepslate versions of a given ore match. Different wood species and stripped variants stay separate.
- Extra breaks normally leave one use on the tool. You can still spend its last use by breaking a block yourself.
- To use a key, select `HOLD_KEY_DOWN` for **Activation** in the mod settings. Assign **Activate Vein Mining** under **Options → Controls → Key Binds → Vein Mining**. Hold it while breaking the first block. The binding starts unassigned. You can also select `CROUCHING` to invert the usual controls.

The [settings guide](docs/settings.md) covers alternate controls, modded ores, block lists, groups and multiplayer rules.

## In game

![Seventeen diamond ores in a stone wall, with three iron ores at the upper left.](docs/media/vein.png)

The same wall before mining. Seventeen connected diamond ores sit beside three iron ores.

![Anvil with an ordinary pickaxe, a Vein Mining book and the enchanted pickaxe result.](docs/media/anvil.png)

Apply the book at an anvil. The last tooltip line explains the active control.

## Compatibility

Version 0.1.0 uses the game's protected player breaks. A cancelled block cannot carry the vein past a gap. The mod skips unloaded chunks, block entities and other unsafe targets. Drops and XP appear at the blocks that produced them. The original can move drops to the first block and disable normal wear and hunger costs. Those overrides are absent here. The [behavior comparison](docs/behavior.md) details the measured differences and safety limits.

## Build and test

The editable mod lives in [mod](mod). Use Blood 0.0.26 with the matching Marrow 0.3.26 CLI, SDK and runtime. The following commands expect `blood` and `marrow` on your path and `MARROW_SDK` and `BLOOD_CC` set for the toolchain.

```sh
work="$(mktemp -d)"
bash tools/blood.sh
python3 tools/package.py "$work/candidate"
```

The packager validates the source, tests it, checks both release layers, then fuses a private local build from the extracted layers with content export disabled. See [testing and rebuilding](docs/testing.md) for setup, gameplay scenarios and instructions for modifying a downloaded copy.

## License and credit

[GNU LGPL version 3 or later](LICENSE) (`LGPL-3.0-or-later`). See [NOTICE](NOTICE), [the original notice](LICENSE-UPSTREAM.txt), [COPYING](COPYING) and [COPYING.LESSER.txt](COPYING.LESSER.txt).

Illusive Soulworks created [Vein Mining](https://github.com/illusivesoulworks/veinmining). FloorIsGround and contributors wrote this independent Blood implementation from documented features and isolated gameplay observations. The distribution includes no upstream binary, logo, SpectreLib, textures or sounds. Minecraft supplies the game resources shown in the unedited gameplay captures. This project is unaffiliated with Illusive Soulworks, Mojang, Microsoft and the Marrow project.
