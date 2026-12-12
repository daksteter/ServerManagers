# Game data scripts

Scripts for adding a new map's or update's content to `src\ARKServerManager\GameData\*.gamedata`: which classes
exist come from the installed server's files, names and engram levels / points from the ARK wiki. Python 3, no
packages. Not part of the build.

Run them with `python -I` and write their output (`assets.txt`, `new.json`, the wiki folder) to a temporary folder,
not the repo.

## Steps

1. **Update a server** to the new build (the profile's **Upgrade / Verify**).
2. **List the server's assets** from its pak indexes (the `.utoc` files; the content itself stays compressed):

   ```powershell
   python -I tools\GameData\utoc_index.py "<server folder>\ShooterGame\Content\Paks" $env:TEMP\gd\assets.txt
   ```

   One line per file: the `.utoc` it's in and the path, such as
   `ShooterGame/Content/Maps/Dragontopia/Dragontopia_WP.umap` (a map's name is its `.umap` under `Content/Maps`).
3. **See what's new**: creatures, engrams, items, spawners, supply crates and drop inventories on the server that
   no `.gamedata` file has, with their paths, counted by folder:

   ```powershell
   python -I tools\GameData\new_classes.py $env:TEMP\gd\assets.txt src\ARKServerManager\GameData $env:TEMP\gd\new.json
   ```

   Most of what it lists was left out on purpose (test items, cosmetic packs, mission variants); the new content is
   usually in one folder, such as `Content/Dragontopia`.
4. **Look it up on the wiki**: names by blueprint path, engram levels and points, creature name tags:

   ```powershell
   python -I tools\GameData\wiki_cargo.py Dragontopia $env:TEMP\gd\wiki
   ```

   The wiki fills in over the weeks after a release; run it again later for more.
5. **Write the entries** into a script like `dragontopia_gamedata.py` (its lists are the Dragontopia data; copy it
   for another map), run it with `--check`, then without. It refuses classes that aren't on the server or are
   already in another file, and keeps the files' format (2-space JSON, CRLF, no BOM).
6. **A new mod group** needs a label (`Mod_<Name>` in `Globalization\en-US\en-US.xaml`) and a row colour (the three
   `DataTrigger`s on `Mod` in `UserControls\ServerSettingsControl.xaml`).
7. **Check it** in the test copy (`tools\UiDriver`): `Find-GridText.ps1` prints the rows of a grid that match a
   pattern, such as the engram grid's (`-GridId EngramsOverrideGrid`).

## Rules

As in the first pass (`docs\PORTING-PLAN.md`, M6):

- Creatures, items and engrams get the wiki's names. Engrams only where the wiki gives level and points (wrong
  defaults would be worse than a missing row; anything can still be added by class name).
- Spawners, supply crates and drop inventories are named from their class names, in the existing files' style.
- Left out: mission and taming-helper variants, base classes, test and trailer classes.
- A creature's spawn-weight cells need its name tag (from the wiki's Creature IDs page); without one they stay
  hidden.
