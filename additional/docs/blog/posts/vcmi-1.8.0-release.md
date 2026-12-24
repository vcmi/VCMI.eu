---
categories:
  - Releases
  - Stable
date: 2026-12-24
---

# VCMI 1.8.0 released

A new major release just arrived: VCMI 1.8.0! This time we focused on performance, much better support for Horn of the Abyss, smarter random maps and the first steps of Lua scripting.

<!-- more -->

## Faster everywhere

The game is now rendered on the GPU, which greatly improves overall performance, including adventure map rendering. Startup is much faster, especially with a large number of mods, and map lists load quicker. Save games are now compressed and use several times less disk space.

## Horn of the Abyss

Support for HotA has improved greatly: HotA 1.8.1 maps and campaigns can now be played, including maps that use HotA scripting (Extended Event System). We also added Airships, Quest Gates, Seer Huts with multiple quests, the Temple of Loyalty, the Warlock's Lab and many map options from HotA.

## Enemy turn replay and interface improvements

You can now watch a replay of the enemy turn. The adventure map shows heroes semi-transparent when they are behind other map objects, and a new Scenario Event Journal in the Quest Log records all event messages since the start of the game. The town screen got a radial wheel for commonly used buildings, maps and saves can be searched in the map selection, and hero costume sets can be saved and loaded directly on the adventure map. In combat, spells like Earthquake and Chain Lightning got their animations, and town gates now open and close during sieges.

## Random maps

The random map generator received major improvements: better zone placement with fewer monoliths, curved roads, more varied zone shapes and richer treasures. You can also choose the type of map layers, for example to create a map with two underground layers.

## Smarter AI

The adventure AI Nullkiller2 can now use Dimension Door and Castle Gate, considers escaping from dangerous situations and reconsiders its plan when a task fails. The first version of Nullkiller was removed. The machine learning based combat AI MMAI was updated to a new version and is no longer experimental. Battle AI and MMAI can now use basic tactics logic.

## Closer to Heroes 3

Gameplay mechanics received a long list of "works like H3" fixes, from combat details like damage and curse chances to adventure map objects, spells and campaign scenarios. For example, Angelic Alliance now affects all armies of a player, and Yog, Gem, Gelu and Xeron behave in campaigns as in the original game.

## Launcher, updates and more platforms

VCMI now updates automatically on Windows and shows update notifications on all platforms. The first launch wizard was redesigned, with clearer options to import the game data and automatic detection of game installations. Each playthrough now stores its saves, including autosaves, in its own directory, and saves can be imported and exported in the Launcher. The map editor is now available on Android and on iPads, the Heroes 3 Demo is supported, and support for Lithuanian, Faroese and Norwegian was added.

## Map editor and modding

The map editor now shows its objects in an icon grid like in H3, can add map layers such as the underground, and supports Seer Huts with multiple quests.

For modders, 1.8 adds initial support for Lua scripting: all spell effects are now defined in Lua, damage calculation is fully scriptable, and battle events and special creature abilities can be implemented as scripts. Random map templates can add custom Pandora's Boxes, Seer Huts and one-way Monoliths, and mods can define additional mines, multiple native terrains for factions and custom rumours.

## Full changelog

There are hundreds of other improvements under the hood, from stability fixes to interface tweaks and modding extensions. Check the complete [changelog](https://vcmi.eu/ChangeLog/) for all details. Grab the latest build from [our downloads](https://vcmi.eu/download/) and have fun exploring the world of VCMI!
