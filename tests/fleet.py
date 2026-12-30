#!/usr/bin/env python3
"""Build disposable gameplay scenarios and verify them with Marrow Fleet."""

import argparse
import json
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]
READY = "Vein Mining 0.1.0 ready"
ENCH = "veinmining:vein_mining"
PICK = f'diamond_pickaxe[enchantments={{"{ENCH}":1}}]'
COMMON_FAIL = (r"TRAP_|QUARANTINED|FATAL|CMD_EXEC_FAIL|Unknown (?:block|item|enchantment)|"
               r"Unknown or incomplete command|Failed to parse (?!into SignedJWT)|"
               r"Failed to load (?:tag|registry|data)|Can.t load tag|Couldn.t (?:load|parse)|"
               r"Cannot resolve block or tool lists|SVC_ERR_DENIED|VM_FAIL")
SERVER_FAIL = "re:ERROR|" + COMMON_FAIL


def client_fail(software=False):
    allowed = r"Failed to fetch (?:user properties|Realms feature flags)"
    if software:
        allowed += r"|Failed to create backend Vulkan"
    return (rf"re:/ERROR\]: (?!{allowed})|"
            r"Missing (?:texture|model)|Unable to load model|" + COMMON_FAIL)


OFFLINE = ["Failed to fetch user properties", "Failed to fetch Realms feature flags", "MinecraftClientHttpException"]


def server(args):
    """Start a second JVM against the same world and re-read persisted components."""
    args.extend(["--kind", "server", "--restart", "--level-type", "flat",
                 "--level-seed", "429146", "--cmd-delay", "0.5", "--post-cmd-wait", "2"])
    for restart in (False, True):
        stage = "restart" if restart else "stage1"

        def cmd(command):
            args.extend(["--restart-cmd" if restart else "--server-cmd", command])

        def check(label, test):
            marker = f"VM_{stage.upper()}_{label}_OK"
            cmd(f"execute {test} run say {marker}")
            args.extend([f"--{stage}-expect-log", "[Server] " + marker])

        args.extend([f"--{stage}-expect-log", READY, f"--{stage}-forbid-log", SERVER_FAIL])
        if not restart:
            # The dedicated test world has no players. Keep only the fixture chunk ticking.
            cmd("forceload add 8 8")
            cmd("time set 6000")
            cmd("setblock 8 80 8 minecraft:chest")
            cmd(f'item replace block 8 80 8 container.0 with minecraft:{PICK}')
            cmd(f'item replace block 8 80 8 container.1 with enchanted_book[stored_enchantments={{"{ENCH}":1}}]')
            cmd("setblock 9 80 8 minecraft:deepslate_diamond_ore")
            cmd("setblock 10 80 8 minecraft:diamond_ore")
        check("TOOL", f"if items block 8 80 8 container.0 minecraft:{PICK}")
        check("BOOK", f'if items block 8 80 8 container.1 enchanted_book[stored_enchantments={{"{ENCH}":1}}]')
        check("UNCHANGED", "if block 9 80 8 deepslate_diamond_ore if block 10 80 8 diamond_ore")
        if restart:
            cmd("forceload remove 8 8")
        else:
            cmd("save-all flush")


class Player:
    """Actions performed through an isolated multiplayer client on a local server."""

    def __init__(self, name):
        self.name = name
        self.steps = []
        self.shots = []
        self.markers = []

    def step(self, kind, **kw):
        self.steps.append(dict(type=kind, **kw))

    def cmd(self, text, ms=110):
        self.step("server_cmd", text=text, wait_ms=ms)

    def check(self, name, condition):
        marker = "VM_" + name + "_OK"
        self.step("server_cmd", text=f"execute {condition} run say {marker}",
                  wait_ms=150, expect_log="[Server] " + marker, timeout_ms=10000)
        self.markers.append(marker)

    def wait(self, ms):
        self.step("wait", ms=ms)

    def at(self, x, y, z):
        for i, v in enumerate((x, y, z)):
            self.step("assert_state", path=f"client.player.pos.{i}", equals=v, timeout_ms=40000)

    def aim(self, block):
        # A position update can arrive before the dimension and its chunks render.
        self.step("assert_state", path="client.window_focused", equals=True, timeout_ms=30000)
        self.step("assert_state", path="client.crosshair.id", equals="minecraft:" + block, timeout_ms=45000)

    def shot(self, name):
        self.shots.append(name + ".png")
        self.step("screenshot", file=self.shots[-1])

    def state(self, name):
        self.step("state", save_as=name + ".json")

    def save(self, out, args):
        path = out / (self.name + ".json")
        # A software session can probe Vulkan first and then start OpenGL.
        # Only this explicit mode permits the probe message. The verifier also
        # checks the reason for the probe and the successful renderer startup.
        failures = client_fail(software=args[args.index("--render") + 1] == "software")
        spec = dict(name=self.name, steps=self.steps, expect_shots=self.shots,
                    expect_logs=[READY], forbid_logs=[failures])
        path.write_text(json.dumps(spec, indent=2) + "\n")
        args.extend(["--client", f"{self.name}={path}"])
        for mark in self.markers:
            args.extend(["--server-expect-log", "[Server] " + mark])


def multiplayer(args, width, height):
    args.extend(["--kind", "multiplayer", "--level-type", "flat", "--level-seed", "429146",
                 "--mp-width", str(width), "--mp-height", str(height), "--op-clients",
                 "--server-expect-log", READY, "--server-forbid-log", SERVER_FAIL,
                 "--server-cmd", "gamerule send_command_feedback false",
                 "--server-cmd", "gamerule spawn_mobs false",
                 "--server-cmd", "time set 6000", "--post-cmd-wait", "1"])


def gallery(out, args, close_up=False):
    """Photograph one survival break and assert every cell of the vein and iron seam."""
    multiplayer(args, 1920, 1080)
    p = Player("Quarry")
    p.cmd("gamemode creative Quarry")
    p.cmd("tp Quarry 0.5 -52 0 180 0", 1200)
    vein = [(-1, -60, 0), (-1, -59, 2), (0, -58, 4), (2, -57, 5), (4, -56, 5)]
    for command in (
        "fill -7 -61 -9 13 -53 5 stone",
        "fill -7 -61 -9 13 -53 -6 deepslate",
        "fill -5 -60 -4 11 -55 3 air",
        "fill -5 -61 -4 11 -61 3 deepslate",
        "fill 8 -60 -4 11 -55 -4 stone",
        "fill 6 -60 -5 7 -59 -5 andesite",
        "fill -2 -57 -5 -1 -57 -5 iron_ore",
        "setblock -1 -58 -5 iron_ore",
        "setblock -2 -60 -4 lantern",
        "fill 0 -55 -4 6 -53 -3 air",
        "setblock 1 -58 -2 light[level=14]",
        "setblock 5 -57 -4 light[level=14]",
        "setblock 5 -60 -3 light[level=13]",
        "setblock -1 -59 -3 light[level=14]",
        "setblock 0 -60 2 anvil[facing=north]",
    ):
        p.cmd(command)
    for lo, y, hi in vein:
        p.cmd(f"fill {lo} {y} -5 {hi} {y} -5 diamond_ore")
    if close_up:
        # Double the native GUI scale in Video Settings for the anvil image.
        # The output remains an unedited 1920 x 1080 gameplay capture.
        p.step("key", key="escape", action="tap")
        p.wait(950)
        for x, y in [(427, 225), (401, 125), (560, 115), (400, 115)]:
            p.step("click", x=x, y=y, space="gui")
            p.wait(950)
        p.state("scale")
        for _ in range(3):
            p.step("key", key="escape", action="tap")
            p.wait(600)
    p.cmd("tp Quarry 0.5 -60 0.0 0 28")
    p.cmd("gamemode survival Quarry")
    p.cmd("experience set Quarry 40 levels")
    p.cmd("item replace entity Quarry hotbar.0 with diamond_pickaxe")
    p.cmd(f'item replace entity Quarry hotbar.1 with enchanted_book[stored_enchantments={{"{ENCH}":1}}]')
    p.step("select_hotbar", slot=0)
    p.wait(900)
    p.step("interact", pos=[0, -60, 2], face="north")
    p.wait(800)
    for slot in [30, 0, 31, 1]:
        p.step("click_menu_slot", slot=slot)
        p.wait(350)
    p.wait(650)
    p.wait(8500)
    p.state("anvil")
    p.step("mouse_move", space="fb", x=1176 if close_up else 1068, y=428 if close_up else 484)
    p.wait(650)
    p.shot("anvil")
    for slot in [2, 30]:
        p.step("click_menu_slot", slot=slot)
        p.wait(400)
    p.step("key", key="escape", action="tap")
    p.wait(650)
    p.check("ANVIL", f"if items entity Quarry weapon.mainhand {PICK} if entity @a[name=Quarry,level=38]")
    if close_up:
        p.save(out, args)
        return
    p.cmd("setblock 0 -60 2 chest[facing=north]")
    camera = "tp Quarry 0.5 -60 0.2 -166 -3"
    p.cmd(camera)
    p.at(0.5, -60, 0.2)
    p.wait(13100)
    p.state("view")
    p.shot("vein")
    p.step("dig", pos=[1, -59, -5], face="south", expected_ticks=18, timeout_ticks=80)
    p.wait(1450)
    p.cmd(camera, 2100)
    p.shot("hollow")
    p.state("mined")
    p.check("HOLLOW", " ".join(f"if block {x} {y} -5 air" for a, y, b in vein for x in range(a, b + 1)))
    p.check("EDGE", "if block -2 -57 -5 iron_ore if block -1 -57 -5 iron_ore if block -1 -58 -5 iron_ore "
            "if block 0 -57 -5 stone if block 3 -59 -5 stone if block 5 -58 -5 stone")
    p.check("GALLERY_WEAR", "if items entity Quarry weapon.mainhand diamond_pickaxe[damage=17]")
    p.cmd("item replace block 0 -60 2 container.13 from entity Quarry weapon.mainhand")
    p.cmd("item replace entity Quarry weapon.mainhand with air")
    p.cmd("tp Quarry 0.5 -60 0.0 0 27", 500)
    p.step("interact", pos=[0, -60, 2], face="north")
    p.wait(900)
    p.wait(11300)
    p.state("chest")
    p.step("mouse_move", space="fb", x=960, y=460)
    p.wait(650)
    p.shot("tooltip")
    p.save(out, args)


class Client:
    def __init__(self, title):
        self.title = title
        self.steps = []
        self.shots = []
        self.markers = []

    def cmd(self, text):
        self.steps.append(dict(type="cmd", text="/" + text))

    def act(self, name, **kw):
        self.steps.append(dict(type="act", body=dict(type=name, **kw)))

    def wait(self, ticks=8):
        self.steps.append(dict(type="wait", ticks=ticks))

    def block(self, x, name, y=-59, z=-3):
        block = name if ":" in name else "minecraft:" + name
        self.steps.append(dict(type="block_state", pos=[x, y, z], block=block))

    def check(self, label, condition):
        assert label not in self.markers
        self.markers.append(label)
        self.cmd(f"execute {condition} run say VM_{label}_OK")

    def wear(self, label, n):
        self.check(label, f"if items entity @p weapon.mainhand *[damage={n}]")

    def hold(self, key, pressed):
        self.act("key", key=key, action="down" if pressed else "up")
        self.wait(6)

    def setup(self):
        self.cmd("fill -4 -61 -8 9 -61 3 stone")
        self.cmd("tp @p 0.5 -60 0.5 180 0")
        self.cmd("scoreboard objectives add vmcheck dummy")
        self.act("select_hotbar", slot=0)
        self.wait(12)

    def equip(self, tool=PICK):
        self.cmd("item replace entity @p hotbar.0 with " + tool)
        self.wait(6)

    def line(self, n=8, block="diamond_ore", tool=PICK):
        # Give every cleanup command a positive result even after no-drop cases.
        self.cmd("setblock 9 -60 -5 stone")
        self.cmd("fill -1 -60 -5 9 -57 -2 air")
        self.cmd('summon item -3 -53 1 {Item:{id:"minecraft:dirt",count:1}}')
        self.cmd("summon experience_orb -3 -53 1")
        self.cmd("kill @e[type=item]")
        self.cmd("kill @e[type=experience_orb]")
        if tool:
            self.equip(tool)
        self.cmd(f"fill 0 -59 -3 {n - 1} -59 -3 {block}")

    def mine(self, ticks=40):
        self.wait(6)
        self.act("dig", pos=[0, -59, -3], face="south", expected_ticks=18, timeout_ticks=max(ticks, 80))
        # A cold renderer can take longer than the default five seconds to
        # rebuild a large vein. Require the same ticks, frames and world state.
        self.steps.append(dict(type="wait", body=dict(ticks=ticks, timeout_ms=20000)))
        self.steps.append(dict(type="wait", body=dict(frames=5, timeout_ms=20000)))
        self.block(0, "air")

    def drops(self, label, item, count):
        self.cmd("scoreboard players set #drops vmcheck 0")
        sel = f'@e[type=item,nbt={{Item:{{id:"minecraft:{item}"}}}}]'
        self.cmd(f"execute as {sel} store result score @s vmcheck run data get entity @s Item.count")
        self.cmd(f"execute as {sel} run scoreboard players operation #drops vmcheck += @s vmcheck")
        self.check(label, f"if score #drops vmcheck matches {count}")

    def save(self, out, args):
        spec = dict(id="vein_mining_" + self.title, mc_versions=["26.4.1"], timeout_ms=420000,
                    strict_input=True, strict_logs=True, allow_log_patterns=OFFLINE,
                    world=dict(name="quarry", preset="superflat", mode="creative", cheats=True,
                               time="noon", weather="clear", difficulty="normal"),
                    steps=self.steps, assertions=[dict(type="block_state", pos=[0, -61, 0], block="minecraft:stone")])
        if self.title == "chunks":
            spec["options"] = {"renderDistance": 5, "simulationDistance": 5}
        path = out / (self.title + ".json.txt")
        path.write_text(json.dumps(spec, indent=2) + "\n")
        args.extend(["--kind", "client", "--scenario", str(path), "--expect-log", READY,
                     "--forbid-log", client_fail()])
        for label in self.markers:
            args.extend(["--expect-log", "[Server] VM_" + label + "_OK"])
        for shot in self.shots:
            args.extend(["--expect-shot", shot])


def behavior(s):
    s.setup()
    s.cmd("gamemode survival @p")
    s.line(tool="diamond_pickaxe")
    s.cmd(f"enchant @p {ENCH} 1")
    s.wait()
    s.check("ENCHANTED", f"if items entity @p weapon.mainhand {PICK}")
    s.mine()
    for x in range(1, 8):
        s.block(x, "air")
    s.wear("EIGHT_WEAR", 8)
    s.cmd("execute store result score #food vmcheck run data get entity @p foodExhaustionLevel 1000")
    s.check("EIGHT_FOOD", "if score #food vmcheck matches 39..41")
    s.drops("EIGHT_DROPS", "diamond", "8")
    s.check("XP", "if entity @e[type=experience_orb]")
    s.line(tool="diamond_pickaxe")
    s.mine()
    s.block(1, "diamond_ore")
    s.wear("PLAIN", 1)
    s.line()
    s.hold("left_shift", True)
    s.mine()
    s.hold("left_shift", False)
    s.block(1, "diamond_ore")
    s.wear("CROUCH", 1)
    s.line(block="stone")
    s.mine()
    s.block(1, "stone")
    s.wear("STONE", 1)
    s.line(1)
    s.cmd("setblock 1 -58 -4 deepslate_diamond_ore")
    s.cmd("setblock 2 -58 -4 diamond_ore")
    s.cmd("setblock 3 -58 -4 iron_ore")
    s.cmd("setblock 4 -58 -4 diamond_ore")
    s.mine()
    s.block(1, "air", -58, -4)
    s.block(2, "air", -58, -4)
    s.block(3, "iron_ore", -58, -4)
    s.block(4, "diamond_ore", -58, -4)
    s.wear("CORNER", 3)
    s.line(3, "oak_log", PICK.replace("pickaxe", "axe"))
    s.cmd("setblock 3 -59 -3 oak_log[axis=z]")
    s.cmd("setblock 4 -59 -3 spruce_log")
    s.cmd("setblock 2 -58 -3 stripped_oak_log")
    s.mine()
    s.block(3, "air")
    s.block(4, "spruce_log")
    s.block(2, "stripped_oak_log", -58)
    s.wear("LOG_AXIS", 4)
    s.line(tool=PICK.replace("diamond_pickaxe", "golden_pickaxe"))
    s.mine(45)
    s.block(7, "air")
    s.wear("WRONG_TIER", 8)
    s.check("NO_LOOT", "unless entity @e[type=item] unless entity @e[type=experience_orb]")
    s.line(tool=PICK[:-2] + ',"minecraft:silk_touch":1}]')
    s.mine()
    s.block(7, "air")
    s.wear("SILK", 8)
    s.drops("SILK_ORE", "diamond_ore", "8")
    s.check("NO_SILK_XP", "unless entity @e[type=experience_orb]")
    s.line(tool=PICK[:-2] + ',"minecraft:fortune":3}]')
    s.cmd("fill 0 -58 -3 7 -57 -3 diamond_ore")
    s.mine()
    s.block(7, "air")
    s.wear("FORTUNE", 24)
    s.drops("FORTUNE_COUNT", "diamond", "25..96")
    s.line(tool=PICK[:-2] + ',"minecraft:unbreaking":3}]')
    s.cmd("fill 0 -58 -3 7 -57 -3 diamond_ore")
    s.mine()
    s.block(7, "air", -57)
    s.check("UNBREAKING", "if items entity @p weapon.mainhand diamond_pickaxe[damage~{damage:{max:23}}]")
    for uses in (4, 2, 1):
        s.line(tool=PICK[:-1] + f",damage={1561 - uses}]")
        s.mine()
        s.block(max(0, uses - 2), "air")
        s.block(max(1, uses - 1), "diamond_ore")
        if uses > 1:
            s.wear(f"SAVE_{uses}", 1560)
        else:
            s.check("LAST_USE", "unless items entity @p weapon.mainhand *")
    s.cmd("gamemode creative @p")
    s.line()
    s.mine()
    s.block(7, "air")
    s.wear("CREATIVE", 0)
    s.check("CREATIVE_NO_LOOT", "unless entity @e[type=item] unless entity @e[type=experience_orb]")
    s.line(tool=PICK[:-1] + ",damage=1560]")
    s.mine()
    s.block(1, "diamond_ore")
    s.wear("CREATIVE_LAST", 1560)
    s.line()
    s.cmd("fill 0 -59 -3 59 -59 -3 diamond_ore")
    s.wait(15)
    s.mine(35)
    s.block(49, "air")
    s.block(50, "diamond_ore")
    s.check("CAP", "if block 49 -59 -3 air if block 50 -59 -3 diamond_ore if block 59 -59 -3 diamond_ore")
    s.cmd("fill 0 -59 -3 59 -59 -3 air")
    s.cmd("gamemode survival @p")
    s.line()
    for i in range(1, 9):
        s.cmd(f"item replace entity @p hotbar.{i} with dirt 64")
    for i in range(27):
        s.cmd(f"item replace entity @p inventory.{i} with dirt 64")
    s.mine()
    s.block(7, "air")
    s.drops("FULL_INVENTORY", "diamond", "8")
    s.check("NO_REPLACEMENT", "if items entity @p hotbar.8 dirt if items entity @p inventory.26 dirt")
    s.wait()


def barriers(out, args):
    """Two real players work at the same time, with a veto covering only one lane."""
    multiplayer(args, 960, 540)
    args.extend(["--server-expect-log", "VM_PROBE_READY", "--server-expect-log", "VM_PROBE_VETO_SOURCE",
                 "--server-expect-log", "VM_PROBE_VETO_EXTRA"])
    a, b = Player("Quarry"), Player("Basalt")

    def meet(name):
        for player in [a, b]:
            player.step("barrier", name=name, timeout_ms=180000)

    meet("joined")
    a.cmd("gamemode creative @a")
    a.cmd("tp @a 0.5 -55 0.5 180 0", 1300)
    a.cmd("fill -4 -61 -8 9 -61 12 stone")
    a.cmd("tp Quarry 0.5 -60 0.5 180 0")
    a.cmd("tp Basalt 0.5 -60 8.5 180 0")
    a.cmd("fill 0 -59 -3 7 -59 -3 diamond_ore")
    a.cmd("setblock 2 -61 -3 gold_block")
    a.cmd("fill 0 -59 5 7 -59 5 diamond_ore")
    a.cmd(f"item replace entity @a hotbar.0 with {PICK}")
    a.cmd("gamemode survival @a")
    meet("loaded")
    for p, z in ((a, 0.5), (b, 8.5)):
        p.at(0.5, -60, z)
        p.step("select_hotbar", slot=0)
        p.wait(900)
        p.aim("diamond_ore")
    meet("swing")
    for p, z in ((a, -3), (b, 5)):
        p.step("dig", pos=[0, -59, z], face="south", expected_ticks=18, timeout_ticks=80)
        p.wait(3500)
        p.state("after")
    meet("finished")
    a.check("DENY", "if block 0 -59 -3 air if block 1 -59 -3 air " +
            " ".join(f"if block {x} -59 -3 diamond_ore" for x in range(2, 8)))
    a.check("OTHERS", " ".join(f"if block {x} -59 5 air" for x in range(8)))
    a.check("OWNS", "if items entity Quarry weapon.mainhand diamond_pickaxe[damage=2] "
            "if items entity Basalt weapon.mainhand diamond_pickaxe[damage=8]")
    a.cmd("gamemode creative Quarry")
    a.cmd("fill 0 -59 -3 7 -59 -3 diamond_ore")
    a.cmd("setblock 2 -61 -3 stone")
    a.cmd("setblock 0 -61 -3 gold_block")
    a.cmd("tp Quarry 0.5 -60 0.5 180 0", 800)
    a.aim("diamond_ore")
    a.step("click", x=480, y=270, space="fb", button="left", action="tap")
    a.wait(700)
    a.check("ROOT_VETO", "if block 0 -59 -3 diamond_ore if block 1 -59 -3 diamond_ore")
    a.cmd("setblock 0 -61 -3 stone")
    a.cmd("tick freeze", 550)
    a.aim("diamond_ore")
    a.step("click", x=480, y=270, space="fb", button="left", action="tap")
    a.wait(900)
    a.check("FREEZE", "if block 0 -59 -3 air if block 1 -59 -3 diamond_ore")
    a.cmd("tick unfreeze", 600)
    a.check("NO_REPLAY", "if block 1 -59 -3 diamond_ore if block 7 -59 -3 diamond_ore")
    a.cmd("execute in minecraft:the_nether run tp Quarry 0.5 170 0.5 180 0", 1100)
    a.cmd("execute in minecraft:the_nether run fill -2 169 -7 9 169 2 stone")
    a.cmd("execute in minecraft:the_nether run tp Quarry 0.5 170 0.5 180 0", 650)
    a.at(0.5, 170, 0.5)
    a.cmd("execute in minecraft:the_nether run fill 0 171 -3 4 171 -3 nether_quartz_ore", 900)
    a.cmd("gamemode survival Quarry", 650)
    a.aim("nether_quartz_ore")
    a.step("dig", pos=[0, 171, -3], face="south", expected_ticks=18, timeout_ticks=80)
    a.wait(3500)
    a.check("NETHER", "if block 1 -59 -3 diamond_ore in minecraft:the_nether "
            "if block 0 171 -3 air if block 4 171 -3 air "
            "if items entity Quarry weapon.mainhand diamond_pickaxe[damage=7]")
    a.step("disconnect")
    a.check("LEFT", "unless entity @a[name=Quarry] if entity @a[name=Basalt] if block 1 -59 -3 diamond_ore")
    a.step("reconnect")
    a.at(0.5, 170, 0.5)
    a.check("REJOIN", "if items entity Quarry weapon.mainhand diamond_pickaxe[damage=7] "
            "if items entity Basalt weapon.mainhand diamond_pickaxe[damage=8] if block 1 -59 -3 diamond_ore")
    a.cmd("tp Quarry 0.5 -60 0.5 180 0", 1000)
    a.at(0.5, -60, 0.5)
    a.cmd("setblock 0 -59 -3 diamond_ore", 800)
    a.aim("diamond_ore")
    a.step("dig", pos=[0, -59, -3], face="south", expected_ticks=18, timeout_ticks=80)
    a.wait(3500)
    a.check("RETURN", "if block 7 -59 -3 air if items entity Quarry weapon.mainhand diamond_pickaxe[damage=15]")
    meet("verified")
    for player in (a, b):
        player.save(out, args)


def table(s):
    """Make sixty real level-30 choices. Only lapis, ordinary picks and XP are supplied."""
    s.setup()
    s.cmd("fill -2 -60 -5 2 -60 -1 bookshelf")
    s.cmd("fill -1 -60 -4 1 -60 -2 air")
    s.cmd("setblock 0 -60 -1 air")
    s.cmd("setblock 0 -60 -3 enchanting_table")
    s.cmd("tp @p 0.5 -60 0.5 180 23")
    s.cmd("gamemode survival @p")
    s.cmd("experience set @p 300 levels")
    s.cmd("data modify storage vmprobe:table picks set value []")
    s.wait(12)
    s.act("interact", pos=[0, -60, -3], face="south")
    s.wait(14)

    def click(x, y):
        s.act("click", x=x, y=y, space="gui")
        s.wait(5)

    for batch in range(3):
        s.cmd("item replace entity @p hotbar.1 with lapis_lazuli 60")
        s.wait(6)
        click(266, 247)
        click(275, 152)
        for _ in range(20):
            s.cmd("item replace entity @p hotbar.0 with diamond_pickaxe")
            s.wait(5)
            click(248, 247)
            click(255, 152)
            click(347, 153)
            click(255, 152)
            click(248, 247)
            s.cmd("data modify storage vmprobe:table picks append from entity @p SelectedItem")
        s.check("XP_" + str(batch), "if entity @p[level=" + str(240 - batch * 60) + "]")
    s.act("key", key="escape", action="tap")
    s.wait(10)
    s.check("TABLE", 'if data storage vmprobe:table picks[{id:"minecraft:diamond_pickaxe",'
            'components:{"minecraft:enchantments":{"veinmining:vein_mining":1}}}]')
    s.check("LAPIS", "unless items entity @p inventory.* lapis_lazuli unless items entity @p hotbar.* lapis_lazuli")
    s.wait()


def library(s):
    """Generate a vanilla library chest on open, then use its book at a real anvil."""
    s.setup()
    s.cmd("gamemode survival @p")
    s.cmd("tp @p 0.5 -60 0.5 180 21")
    # In an otherwise unmodified 26.4.1 world with this mod, seed 42 gives
    # a mixed book in slot 23. No book or enchantment is supplied by command.
    s.cmd('setblock 0 -60 -3 chest{LootTable:"minecraft:chests/stronghold_library",LootTableSeed:42L}')
    s.check("SEALED", "if data block 0 -60 -3 LootTable unless data block 0 -60 -3 Items[0]")
    s.wait(12)
    s.act("interact", pos=[0, -60, -3], face="south")
    s.wait(30)
    # Look for the requested entry even if the book has another enchantment.
    book = ('id:"minecraft:enchanted_book",components:{"minecraft:stored_enchantments":'
            '{"veinmining:vein_mining":1}}')
    s.cmd('tellraw @p {"nbt":"Items[{Slot:23b}]","block":"0 -60 -3"}')
    s.check("LIBRARY", "unless data block 0 -60 -3 LootTable if data block 0 -60 -3 "
            "Items[{Slot:23b," + book + "}]")

    def transfer(points):
        for x, y in points:
            s.act("click", x=x, y=y, space="gui")
            s.wait(7)
        s.act("key", key="escape", action="tap")
        s.wait(10)

    transfer([(338, 158), (266, 247)])
    s.check("BOOK_CARRIED", "if data entity @p Inventory[{Slot:1b," + book + "}]")
    s.cmd("setblock 0 -60 -3 anvil")
    s.cmd("experience set @p 30 levels")
    s.equip("diamond_pickaxe")
    s.act("interact", pos=[0, -60, -3], face="south")
    s.wait(14)
    transfer([(248, 247), (267, 152), (266, 247), (316, 152), (374, 152), (248, 247)])
    s.check("LIBRARY_PICK", f"if items entity @p hotbar.0 {PICK} unless items entity @p hotbar.1 * "
            "if entity @p[level=28]")
    s.cmd("tp @p 0.5 -60 0.5 180 0")
    s.line(tool=None)
    s.mine()
    for x in range(1, 8):
        s.block(x, "air")
    s.wear("LIBRARY_WEAR", 8)
    s.drops("LIBRARY_DROPS", "diamond", 8)
    s.wait()


def acquisition(s):
    """Sample native power rolls and ordinary trade and loot enchantment pools."""
    s.setup()
    for table, item, expected in [
        ("picks", "diamond_pickaxe", True), ("books", "enchanted_book", True),
        ("tradeable", "enchanted_book", True), ("treasure", "enchanted_book", True),
        ("low", "diamond_pickaxe", False), ("wrong", "diamond_sword", False),
    ]:
        s.cmd("random reset vmprobe:" + table + " 431611 false false")
        s.cmd("loot spawn 4 -59 -5 loot vmprobe:" + table)
        comp = "stored_enchantments" if item == "enchanted_book" else "enchantments"
        s.wait(5)
        matched = f'@e[type=item,nbt={{Item:{{id:"minecraft:{item}",components:{{"minecraft:{comp}":{{"{ENCH}":1}}}}}}}}]'
        s.check("ROLL_" + table.upper(), 'if entity @e[type=item] ' +
                ("if" if expected else "unless") + " entity " + matched)
        s.cmd("kill @e[type=item]")
        s.wait(6)


def probe(s):
    """Exercise cross-mod tag resolution, an independent claim and two break-time races."""
    s.setup()
    s.cmd("gamemode survival @p")
    s.line(block="vmprobe:crystal")
    s.mine()
    s.block(7, "air")
    s.wear("TAGGED", 8)
    s.drops("SHARDS", "amethyst_shard", "8")
    s.line(block="vmprobe:matrix")
    s.mine()
    s.block(1, "vmprobe:matrix")
    s.wear("UNTAGGED", 1)
    s.drops("SINGLE_SHARD", "amethyst_shard", "1")
    s.line(1, "diamond_ore")
    s.cmd("setblock 1 -59 -3 vmprobe:crystal")
    s.cmd("setblock 2 -59 -3 deepslate_diamond_ore")
    s.mine()
    s.block(1, "air")
    s.block(2, "air")
    s.wear("MIXED", 3)
    s.drops("BOTH_VANILLA", "diamond", "2")
    s.drops("ONE_MODDED", "amethyst_shard", "1")
    s.line()
    s.cmd("setblock 2 -61 -3 gold_block")
    s.mine()
    s.block(1, "air")
    for i in range(2, 8):
        s.block(i, "diamond_ore")
    s.wear("VETO", 2)
    s.drops("UNTAXED_VETO", "diamond", "2")
    s.cmd("setblock 2 -61 -3 stone")
    s.line(8, "oak_log", PICK.replace("pickaxe", "axe"))
    s.cmd("setblock 1 -61 -3 emerald_block")
    s.mine()
    s.block(1, "air")
    s.check("ROTATED", "if block 2 -59 -3 oak_log[axis=z] if block 3 -59 -3 oak_log[axis=y]")
    s.wear("STOP_ROTATION", 2)
    s.line()
    s.cmd("setblock 1 -61 -3 lapis_block")
    s.mine()
    s.block(1, "air")
    s.block(2, "diamond_ore")
    s.wear("STOP_REPLACE", 2)
    s.wait()


def policy(s):
    s.setup()
    s.cmd("gamemode survival @p")
    s.line(block="iron_ore")
    s.mine()
    s.block(1, "iron_ore")
    s.wear("NOT_CROUCHING", 1)
    s.hold("left_shift", True)
    s.line(block="iron_ore")
    s.mine()
    s.block(3, "air")
    s.block(4, "iron_ore")
    s.wear("CROUCH_FOUR", 4)
    s.cmd("execute store result score #food vmcheck run data get entity @p foodExhaustionLevel 1000")
    s.check("DOUBLE_COST", "if score #food vmcheck matches 39..41")
    s.line(1, "iron_ore")
    s.cmd("setblock 1 -58 -4 iron_ore")
    s.mine()
    s.block(1, "iron_ore", -58, -4)
    s.wear("NO_DIAGONALS", 1)
    s.line(block="iron_ore", tool=PICK.replace("diamond_pickaxe", "golden_pickaxe"))
    s.mine(45)
    s.block(1, "iron_ore")
    s.wear("CORRECT_TOOL", 1)
    s.line()
    s.mine()
    s.block(1, "diamond_ore")
    s.wear("DENY", 1)
    s.line(3, "deepslate_diamond_ore")
    s.cmd("setblock 1 -59 -3 diamond_ore")
    s.mine()
    s.block(1, "diamond_ore")
    s.block(2, "deepslate_diamond_ore")
    s.wear("DENIED_BRIDGE", 1)
    s.line(4, "oak_log", PICK.replace("pickaxe", "axe"))
    s.mine()
    s.block(1, "oak_log")
    s.wear("DENY_TAG", 1)
    s.line(1, "granite")
    s.cmd("setblock 1 -59 -3 diorite")
    s.cmd("setblock 2 -59 -3 andesite")
    s.mine()
    s.block(1, "air")
    s.block(2, "andesite")
    s.wear("GROUP", 2)
    s.line(block="stone", tool=PICK[:-1] + ",damage=1559]")
    s.mine()
    s.block(1, "air")
    s.block(2, "stone")
    s.check("CONSUMED", "unless items entity @p weapon.mainhand *")
    s.line(3, "barrel", PICK.replace("pickaxe", "axe"))
    s.cmd("item replace block 1 -59 -3 container.0 with emerald 42")
    s.mine()
    s.block(1, "barrel")
    s.check("BLOCK_ENTITY", "if items block 1 -59 -3 container.0 emerald[count=42]")
    s.hold("left_shift", False)


def speed(s):
    """Separate minimum speed from harvest tier, with a preset instead of a custom list."""
    s.setup()
    s.cmd("gamemode survival @p")
    s.line(block="oak_log")
    s.mine(70)
    s.wear("SLOW_LOG", 1)
    s.block(1, "oak_log")
    s.line(block="oak_log", tool=PICK.replace("pickaxe", "axe"))
    s.mine()
    s.wear("FAST_LOG", 4)
    s.block(3, "air")
    s.block(4, "oak_log")
    s.line(tool=PICK.replace("diamond_pickaxe", "golden_pickaxe"))
    s.mine(45)
    s.wear("FAST_LOW_TIER", 4)
    s.block(3, "air")
    s.block(4, "diamond_ore")
    s.check("FAST_NO_DROPS", "unless entity @e[type=item] unless entity @e[type=experience_orb]")
    s.line(block="stone")
    s.mine()
    s.block(1, "stone")
    s.wear("PRESET", 1)
    s.wait()


def chunks(s):
    """Build by travel, then mine towards an unloaded far end. No tickets or forced chunks."""
    s.setup()
    for x in (192, 144, 96, 48, 0):
        s.cmd(f"tp @p {x + 23.5} -60 0.5 180 0")
        s.wait(36)
        s.cmd(f"fill {x} -59 -3 {x + 47} -59 -3 diamond_ore")
    s.cmd("tp @p 0.5 -60 0.5 180 0")
    s.cmd("gamemode survival @p")
    # A test-only level of five gives a budget of 250, longer than the vein.
    # This exercises unloaded chunks with an otherwise default server.
    s.equip(PICK.replace(":1}", ":5}"))
    for _ in range(12):
        s.wait(40)
    s.check("FAR_UNLOADED", "if loaded 0 -59 -3 unless loaded 239 -59 -3")
    s.mine(50)
    s.block(7, "air")
    s.check("STILL_UNLOADED", "unless loaded 239 -59 -3")
    s.cmd('execute store result score #used vmcheck run data get entity @p SelectedItem.components."minecraft:damage"')
    s.check("CUT_SHORT", "if score #used vmcheck matches 8..239")
    s.cmd("tp @p 239.5 -60 0.5 180 0")
    s.wait(55)
    s.block(239, "diamond_ore")
    s.cmd('execute store result score #end vmcheck run data get entity @p SelectedItem.components."minecraft:damage"')
    s.check("NO_LATE_WORK", "if loaded 239 -59 -3 if block 239 -59 -3 diamond_ore "
            "if score #used vmcheck = #end vmcheck")
    s.wait()


def limits(s):
    """Probe border checks, native Adventure restrictions and the hard per-break ceiling."""
    s.setup()
    s.cmd("gamemode survival @p")
    s.line()
    s.cmd("worldborder center 0.5 0.5")
    s.cmd("worldborder set 9")
    s.mine()
    s.block(4, "air")
    for x in range(5, 8):
        s.block(x, "diamond_ore")
    s.wear("BORDER", 5)
    s.drops("BORDER_DROPS", "diamond", "5")
    s.cmd("worldborder set 1000")
    s.line(tool=PICK[:-1] + ',can_break={blocks:"minecraft:diamond_ore"}]')
    s.cmd("setblock 2 -59 -3 deepslate_diamond_ore")
    s.cmd("gamemode adventure @p")
    s.mine()
    s.block(1, "air")
    s.block(2, "deepslate_diamond_ore")
    s.block(3, "diamond_ore")
    s.wear("ADVENTURE", 2)
    s.cmd("gamemode survival @p")
    s.line(tool=PICK.replace(":1}", ":6}"))
    s.mine()
    s.block(1, "diamond_ore")
    s.wear("EXCESS_LEVEL", 1)
    s.line()
    s.cmd("gamemode spectator @p")
    s.wait(10)
    s.act("click", x=320, y=180, space="gui", button="left", action="tap")
    s.wait(14)
    s.block(0, "diamond_ore")
    s.block(7, "diamond_ore")
    s.wear("SPECTATOR", 0)
    s.cmd("gamemode survival @p")
    s.line(tool=PICK[:-1] + ",unbreakable={}]")
    s.mine()
    s.block(7, "air")
    s.wear("UNBREAKABLE", 0)
    s.line()
    # 272 reachable ores. The same protected player must be charged for
    # exactly 256. The remaining 16 are counted during fixture cleanup.
    s.cmd("fill -8 -59 -18 8 -59 -3 diamond_ore")
    s.wait(15)
    s.mine(55)
    s.wear("HARD_LIMIT", 256)
    s.drops("LIMIT_DROPS", "diamond", "256")
    s.cmd("execute store result score #left vmcheck run fill -8 -59 -18 8 -59 -3 air replace diamond_ore")
    s.check("SURVIVORS", "if score #left vmcheck matches 16")
    s.wait()


def base(s):
    s.setup()
    s.cmd("gamemode survival @p")
    for tool, label, n in [("diamond_pickaxe", "PLAIN", 3), (PICK, "ADDITIVE", 7),
                           (PICK.replace(":1}", ":2}"), "OVERLEVEL", 11)]:
        s.line(n=8, tool=tool)
        if n > 7:
            s.cmd("fill 0 -58 -3 7 -58 -3 diamond_ore")
        s.mine()
        s.wear("BASE_" + label, n)
        if n <= 7:
            s.block(n - 1, "air")
            s.block(n, "diamond_ore")
        s.drops("LIMIT_" + label, "diamond", str(n))
    s.line()
    s.hold("left_shift", True)
    s.mine()
    s.block(1, "diamond_ore")
    s.wear("BASE_ALTERNATE", 1)
    s.hold("left_shift", False)
    s.line(tool="diamond_sword", block="oak_log")
    s.mine(60)
    s.block(1, "oak_log")
    s.wait()


def enter_bindings(menu):
    menu("key", key="escape", action="tap")
    for x, y in [(267, 180), (399, 125), (400, 47)]:
        menu("click", x=x, y=y, space="gui")
    for _ in range(2):
        menu("scroll", x=280, y=170, dy=-100, space="gui")


def leave_bindings(menu):
    for _ in range(4):
        menu("key", key="escape", action="tap")


def online(out, args):
    """Only one miner binds K. Rejoin while held, then prove binding and release separately."""
    multiplayer(args, 1280, 720)
    cfg = ROOT / "tests" / "config" / "online.bcfg"
    args.extend(["--mod-config", str(cfg) + "=vein-mining.bcfg"])
    a, b = Player("Quarry"), Player("Basalt")

    def meet(name):
        for p in [a, b]:
            p.step("barrier", name=name, timeout_ms=180000)

    def menu(kind, **fields):
        a.step(kind, **fields)
        a.wait(650)

    def row(z):
        a.cmd(f"fill 0 -59 {z} 7 -59 {z} diamond_ore", 500)

    def dig(p, z):
        p.aim("diamond_ore")
        p.step("dig", pos=[0, -59, z], face="south", expected_ticks=18, timeout_ticks=80)
        p.wait(2500)

    meet("joined")
    a.cmd("gamemode creative @a")
    a.cmd("tp @a 0.5 -55 0.5 180 0", 1300)
    a.cmd("fill -4 -61 -8 9 -61 12 stone")
    a.cmd("tp Quarry 0.5 -60 0.5 180 0")
    a.cmd("tp Basalt 0.5 -60 8.5 180 0")
    row(-3)
    row(5)
    a.cmd(f"item replace entity @a hotbar.0 with {PICK}")
    a.cmd("gamemode survival @a")
    meet("ready")
    a.at(0.5, -60, 0.5)
    b.at(0.5, -60, 8.5)
    enter_bindings(menu)
    menu("click", x=396, y=315, space="gui")
    menu("key", key="k", action="tap")
    leave_bindings(menu)
    meet("bound")
    for p in [a, b]:
        p.step("key", key="k", action="down")
        p.wait(1450)
    meet("swing")
    dig(a, -3)
    dig(b, 5)
    b.step("key", key="k", action="up")
    meet("mined")
    a.check("BOUND", "if items entity Quarry weapon.mainhand diamond_pickaxe[damage=7] "
            "if block 6 -59 -3 air if block 7 -59 -3 diamond_ore")
    a.check("INDEPENDENT", "if items entity Basalt weapon.mainhand diamond_pickaxe[damage=1] "
            "if block 0 -59 5 air if block 1 -59 5 diamond_ore")
    a.step("disconnect")
    a.check("KEY_LEFT", "unless entity @a[name=Quarry] if entity @a[name=Basalt]")
    row(-3)
    a.step("reconnect")
    a.at(0.5, -60, 0.5)
    a.step("select_hotbar", slot=0)
    dig(a, -3)
    a.check("KEY_REJOIN", "if items entity Quarry weapon.mainhand diamond_pickaxe[damage=8] "
            "if block 0 -59 -3 air if block 1 -59 -3 diamond_ore")
    row(-3)
    a.cmd("item replace entity Quarry hotbar.0 with diamond_pickaxe")
    a.step("key", key="k", action="down")
    a.wait(1450)
    dig(a, -3)
    a.step("key", key="k", action="up")
    a.check("PLAIN_ONLINE", "if items entity Quarry weapon.mainhand diamond_pickaxe[damage=3] "
            "if block 2 -59 -3 air if block 3 -59 -3 diamond_ore "
            "if items entity Basalt weapon.mainhand diamond_pickaxe[damage=1]")
    meet("done")
    for p in [a, b]:
        p.save(out, args)


def key(s):
    s.setup()
    s.cmd("gamemode survival @p")
    s.line()
    s.mine()
    s.block(1, "diamond_ore")
    s.wear("UNBOUND", 1)
    s.line()
    s.hold("left_shift", True)
    s.mine()
    s.block(1, "diamond_ore")
    s.wear("UNBOUND_CROUCH", 1)
    s.hold("left_shift", False)
    # Default Fleet client window is 1280 x 720 at GUI scale 2. Use real
    # options screens and ordinary input, with no InputWrite capability.
    def menu(kind, **fields):
        s.act(kind, **fields)
        s.steps.append(dict(type="wait", frames=10))

    def click(x, y):
        menu("click", x=x, y=y, space="gui")

    def picture(name):
        s.shots.append(name + ".png")
        s.steps.append(dict(type="screenshot", save=s.shots[-1], non_blank=True))

    enter_bindings(menu)
    click(396, 315)
    menu("key", key="w", action="tap")
    picture("conflict")
    click(463, 315)
    picture("reset")
    click(396, 315)
    menu("key", key="k", action="tap")
    picture("bound")
    leave_bindings(menu)
    s.line()
    s.hold("k", True)
    s.wait(30)
    s.mine()
    s.block(7, "air")
    s.wear("HELD_KEY", 8)
    s.hold("k", False)
    s.line()
    s.mine()
    s.block(1, "diamond_ore")
    s.wear("RELEASE", 1)
    # A key released inside a menu must not survive returning to play.
    s.line()
    s.hold("k", True)
    menu("key", key="e", action="tap")
    s.hold("k", False)
    menu("key", key="escape", action="tap")
    s.wait(25)
    s.mine()
    s.block(1, "diamond_ore")
    s.wear("MENU_RELEASE", 1)
    enter_bindings(menu)
    click(463, 315)
    leave_bindings(menu)
    s.line()
    s.hold("k", True)
    s.mine()
    s.hold("k", False)
    s.block(1, "diamond_ore")
    s.wear("RESET", 1)
    s.wait()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    clients = {"table": table, "library": library, "acquisition": acquisition, "behavior": behavior,
               "probe": probe,
               "policy": policy, "base": base, "key": key, "limits": limits, "speed": speed, "chunks": chunks}
    parser.add_argument("suite", choices=["server", "anvil", "gallery", "multiplayer", "online", *clients])
    parser.add_argument("--hosts", required=True)
    parser.add_argument("--render", choices=("auto", "headless", "gpu", "software"), default="auto",
                        help="Use software for simultaneous clients that would share X11 input focus")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--mod", type=Path, default=ROOT / "mod",
                        help="source directory, unpacked release layers or a compatible local .clot")
    parser.add_argument("--generate-only", action="store_true")
    o = parser.parse_args()
    out = o.output.resolve()
    mod = o.mod.resolve(strict=True)
    if out.is_relative_to(mod) or out.is_relative_to(ROOT / "tests" / "probe"):
        parser.error("Put the output directory outside the input mod and the fixture.")
    out.mkdir(parents=True, exist_ok=False)
    if o.suite in ("probe", "multiplayer", "acquisition") and mod.is_dir():
        # Repeating --mod submits independent jobs. A single directory fuses both.
        group = out / "mods"
        shutil.copytree(mod, group / "vein-mining")
        shutil.copytree(ROOT / "tests" / "probe", group / "probe")
        mod = group
    args = ["marrow-fleet", "run", "--hosts", o.hosts, "--marrow-runtime", "0.3.26",
            "--mod", str(mod), "--out-dir", str(out / "results"),
            "--render", o.render, "--timeout", "900", "--stop-timeout", "100"]
    if o.suite == "server":
        server(args)
    elif o.suite in ("gallery", "anvil"):
        gallery(out, args, close_up=o.suite == "anvil")
    elif o.suite == "online":
        online(out, args)
    elif o.suite == "multiplayer":
        barriers(out, args)
    else:
        s = Client(o.suite)
        clients[o.suite](s)
        if o.suite == "probe":
            for check in ["READY", "VETO_EXTRA", "ROTATE", "REPLACE_HAND"]:
                args.extend(["--expect-log", "VM_PROBE_" + check])
        elif o.suite in ("policy", "base", "key", "limits", "speed"):
            cfg = ROOT / "tests" / "config" / (o.suite + ".bcfg")
            args.extend(["--mod-config", str(cfg) + "=vein-mining.bcfg"])
        s.save(out, args)
    (out / "invocation.json").write_text(json.dumps(args, indent=2) + "\n")
    if not o.generate_only:
        subprocess.run(args, check=True)


if __name__ == "__main__":
    main()
