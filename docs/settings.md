# Controls and server settings

Use Marrow's mod settings or edit `config/vein-mining.bcfg` in the appropriate game directory with the game stopped. The files in [tests/config](../tests/config) are small examples of the format. Install the mod on both sides. Each player controls their input. The server checks every target, rule and cost.

## Player controls

| Client field | Default | Effect |
| --- | --- | --- |
| `activationState` | `STANDING` | Applies when the server requires an enchantment. |
| `activationStateWithoutEnchantment` | `HOLD_KEY_DOWN` | Applies to **all** eligible tools, even enchanted ones, when `maxBlocksBase` is positive. |
| `enableEnchantmentTooltips` | `true` | Shows the current activation hint at the bottom of the enchanted tool's tooltip. |
| `enableEnchantmentWarnings` | `true` | Explains an unused activation key or a missing enchantment when you press the key. |
| `enableEnchantmentNotifications` | `false` | Briefly shows the activation hint above the hotbar when switching to an enchanted tool. |

`STANDING` activates when you are upright. `CROUCHING` activates while you sneak. `HOLD_KEY_DOWN` requires a held key. It stays inactive when unbound. Set or reset **Activate Vein Mining** in the vanilla Key Binds screen. A menu or loss of window focus ends a held input. No key is needed for either stance mode.

To mine only with a held key and see a reminder when changing tools, set the following client options and choose a binding.

```toml
activationState = "HOLD_KEY_DOWN"
enableEnchantmentNotifications = true
```

## Server controls

| Server field | Default | Effect |
| --- | --- | --- |
| `maxBlocksBase` | `0` | Base allowance from 0 to 1,000. Zero requires an enchanted tool. |
| `maxBlocksPerLevel` | `50` | Add 1 to 1,000 blocks per level. The first block counts. |
| `diagonalMining` | `true` | Include edge and corner neighbors. Disable for the six faces only. |
| `requiredDestroySpeed` | `1.0` | Minimum tool speed for each block, from 0 to 100. |
| `requireCorrectTool` | `false` | Require a tool capable of harvesting the block's drops. |
| `preventToolDestruction` | `true` | Preserve the last use on extra breaks. Disable to let normal wear break the tool and stop the operation. |
| `exhaustionMultiplier` | `1.0` | Scale survival exhaustion on harvested extras from 1 to 1,000 times normal. The first block retains its normal cost. |
| `blocks` | `CONFIG_LIST` | Select a preset or the custom list. |
| `blocksListType` | `ALLOW` | In list mode, include only listed blocks or choose `DENY` to exclude them. |
| `blocksList` | `#veinmining:ores,#minecraft:logs` | Comma-separated block IDs or tags. |
| `groupsList` | `default` | Equivalence groups for matching different blocks in the same vein. An empty string requires the same block ID. |

The total is `min(256, maxBlocksBase + level × maxBlocksPerLevel)`. A zero total leaves the player's own break alone. The cap applies even if a configuration or data pack requests more. For example, a base of 3 and 4 blocks per level allow 3 blocks with a plain pickaxe and 7 with a level-one pickaxe. This setting still requires a supported, damageable tool.

## Choosing blocks

`ORES` uses the ore tag. `ORES_LOGS` adds logs. `ORES_STONE` and `ORES_STONE_LOGS` also include the Overworld and Nether base stone tags. Both `ALL` and `NO_BLOCK_ENTITIES` cover all eligible blocks here. Block entities, replacement plants, blocks with nonpositive hardness and the [exclusion tag](../mod/data/veinmining/tags/block/excluded.json) stay excluded in every mode. A preset overrides the custom block list.

To allow ores only, require a harvestable tool and disable diagonal mining, use the following settings.

```toml
blocks = "ORES"
requireCorrectTool = true
diagonalMining = false
```

To enable only certain ore variants and group a modded crystal with them, list each allowed member separately from the group rule. Replace the example namespace with the actual mod's ID.

```toml
blocks = "CONFIG_LIST"
blocksListType = "ALLOW"
blocksList = "#minecraft:diamond_ores,example:crystal"
groupsList = "#minecraft:diamond_ores|example:crystal"
```

To exclude a whole tag and a specific block from otherwise broad mining, use a deny list.

```toml
blocks = "CONFIG_LIST"
blocksListType = "DENY"
blocksList = "#minecraft:logs,minecraft:obsidian"
```

Each name needs a namespace. Prefix a tag with `#`. Separate groups with commas and members of a group with `|`. A group never grants permission to break a denied member. Each candidate must match the original block or share a group with it. Two overlapping groups do not merge transitively.

The `default` groups combine common ore families from Minecraft, `c:ores/<material>` and any available `forge:ores/<material>` tags. The [ore tag](../mod/data/veinmining/tags/block/ores.json) includes ancient debris. Prefer `c:ores` and `c:ores/<material>` for Marrow mods. A data pack may also extend `veinmining:ores`, `veinmining:tools` or `veinmining:excluded`. Resolved server tags are refreshed on a data revision change. Marrow 0.3.26 filters bundled resources under the Forge namespace.

Each list may contain at most 4,096 bytes and 128 explicit selectors. Up to 64 groups fit, including the 26 built-in groups when using `default`. A tag can resolve to 4,096 members and each combined set can contain 8,192. Malformed or oversized lists disable extra breaks. A well-formed absent tag can have no members. Check the spelling of deny-list entries.

## Enchantment properties

The [enchantment data](../mod/data/veinmining/enchantment/vein_mining.json), [tool tag](../mod/data/veinmining/tags/item/tools.json) and [non-treasure membership](../mod/data/minecraft/tags/enchantment/non_treasure.json) use Minecraft 26.4.1's data format. The default maximum level is one. Its weight is 2, its power interval is 15 through 65 and its anvil cost is 4 before the book discount. A configured or command-supplied level from 1 through 5 can contribute to mining. Higher values do not trigger extra breaks.

For a source customization, keep the matching declaration in [lib.blood](../mod/lib.blood) in sync and rebuild. If you change tag membership, preserve other mods' entries. Minecraft's enchanting, villager and loot pools share the non-treasure tag. The older Forge configuration files are not read by this port.
