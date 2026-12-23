# Server config keys

`config_keys.py` lists the config keys an ASA server build reads and compares them with the ones the manager writes
(`src\ARKServerManager\Lib\ServerProfile.cs`). Patch notes leave many out, so run it after a server update, before a
release. Python 3, no packages. Not part of the build. It only reads the server exe and prints names, never paths.

## Steps

1. **Update a server** to the new build (the profile's **Upgrade / Verify**).
2. **Run it** on the server's install folder, with the report going to a temporary folder:

   ```powershell
   python -I tools\ServerConfig\config_keys.py "<server folder>" --wiki > $env:TEMP\keys.txt
   ```

   The report starts with the Steam build and the version the manager shows. `--wiki` marks each name with the ARK
   wiki's `inASA` value from its Server configuration page (only the page name is sent).
3. **Read section 1**, the changes since `baseline.txt`:
   - **Game mode properties** added, removed or changed. A config property is a Game.ini key
     (`[/Script/ShooterGame.ShooterGameMode]`). One that also shows as a new string is read by name from
     GameUserSettings.ini `[ServerSettings]`, like the Dragontopia outpost limits.
   - **New strings** near the keys and launch options the manager writes: usually new GameUserSettings keys or
     launch options. A key read by new code, away from all of those, doesn't show.
4. **Add the settings** to `ServerProfile.cs`, the settings page and `Globalization\en-US\en-US.xaml`, with a unit
   test, like any other setting.
5. **Save the new baseline** and commit it with the settings:

   ```powershell
   python -I tools\ServerConfig\config_keys.py "<server folder>" --save tools\ServerConfig\baseline.txt > $null
   ```

## The rest of the report

2. **The game mode's config properties the manager doesn't write.** Most of them are older and undocumented (see
   `docs\PORTING-PLAN.md`, M7).
3. **Strings near the manager's GameUserSettings keys and launch options that it doesn't write**, run by run. Most
   are keys; some are log text or internal names.
4. **Keys the manager writes that the server doesn't seem to read:** Game.ini keys that aren't config properties of
   the game mode, and GameUserSettings keys and launch options with no UTF-16 literal in the exe. The game content
   (a map's blueprints) can read keys too, and it's compressed in the paks, so "not in the exe" isn't proof.

`--dump <file>` writes every UTF-16 string in the exe with its offset, for a closer look.

## How it works

- **Game.ini:** UE5 compiles each class's reflection data into the exe. The script finds the game mode's property
  table from one of its config properties, `bDisableHexagonStore`. It follows the `FPropertyParams` struct (name,
  flags, type) to the class's array of property pointers, then to the `FClassParams` that points to the array (config
  name `Game`, property count in a UE 5.1+ bitfield). If a later engine version changes that layout, it stops with an
  error instead of reporting nothing.
- **GameUserSettings and launch options:** the server reads these with `GConfig` and `FParse`, so their names are
  UTF-16 literals. The literals of one function sit together in the exe.
- **The build** comes from `steamapps\appmanifest_2430930.acf`, and **the version** from the exe's version resource
  (`ArkVersion`).
- **`baseline.txt`** holds the game mode's properties and the strings within 20 of the manager's keys. A new build is
  compared within 12, so code that moved a little doesn't show as new.
