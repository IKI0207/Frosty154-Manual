# Frosty154 Manual

**Snow and windshield frost for the TCPlanes Tu-154M in Microsoft Flight Simulator 2024**  
Version 1.5.3 · Windows x64 · Source distribution

[Download ZIP](https://github.com/IKI0207/Frosty154-Manual/archive/refs/heads/main.zip) or choose **Code → Download ZIP**.

This edition includes readable Python source, EFB JavaScript and texture assets. It ships without a Windows installer, bundled interpreter or compiled application. Building the packages runs local Python code. Review the scripts first. No administrator rights, pip packages or internet connection are required for the build.

## New in 1.5.3

Choose either the manual workflow below or the optional graphical manager. Both build the same visual effects. Do not install duplicate copies.

**How the model is handled:** Frosty154 reads the installed native glTF, binary geometry and behavior XML. It builds modified copies in a separate simulator package, plus an EFB package. When enabled, the new model definitions override the corresponding originals in the simulator. Original files on disk are left intact. Other add-ons overriding the same model paths may conflict. Rebuild after changing the aircraft version.

### Optional graphical manager from source

With 64-bit Python and Tkinter installed, extract the ZIP outside Community and your library. Open Terminal in the extracted folder and run:

~~~powershell
py -3 Frosty154.py
~~~

1. **Aircraft source** reads the original native aircraft folder, a library containing it, or Community. The manager checks the manifest and model files. A custom folder does not have to be named Community.
2. **Destination** accepts an existing folder on a different drive. Choose Community for direct installation or the physical library folder for Addons Linker. An empty folder works as a destination only. Its parent must also be writable.
3. Close MSFS. Disable existing Frosty154 links. Click **Install** and confirm the physical path. For Linker, enable both generated packages and the aircraft after the build. Use the same physical destination for **Uninstall**. The manager refuses to replace linked Frosty154 entries, incomplete pairs or unrecognized packages.
4. Existing recognized pairs from versions 1.5.1 through 1.5.3 are moved to a dated recovery folder beside the destination. Keep backups disabled. Folder preferences are stored locally under %LOCALAPPDATA%/IKI_SIMOPS/Frosty154.

## What you get

- Weather-driven or manual wing and fuselage snow, with independent windshield frost controls on the EFB.
- Glass heating, residual frost, meltwater and wiper effects.
- Optional GSX Pro ground de-icing integration.

Visual effects only. The builder generates two separate Community packages using your local aircraft files. It leaves the base aircraft and flight dynamics unchanged.

## Before you start

- Install TCPlanes Tu-154M **0.10.0** locally or through MSFS Addons Linker. Other model versions are unsupported.
- Use **64-bit Python 3.12 or newer** from [python.org](https://www.python.org/downloads/windows/). The offline build was tested with Python 3.15.
- Allow at least 1 GB free for the build and additional space for the installed copy. Close MSFS.
- If you already use the MSI edition, remove its simulator packages with **Uninstall** in the Frosty154 manager first. Do not combine editions.

## Manual build without the manager

1. Extract the entire ZIP to a writable folder **outside Community**. Do not run from inside the archive.
2. Open the folder containing **build.py**. Right-click an empty area and choose **Open in Terminal**.
3. Run this command in the terminal.

~~~powershell
py -3 build.py
~~~

4. Paste the full path to your **tu154m-fs-native** folder (the one containing manifest.json) and press Enter. You may also select Community or a library folder containing this package. If the Python launcher is unavailable, use **python build.py** with a compatible Python installation.
5. Wait for **Verified**. The builder checks the model buffers, visibility bindings and file lists before it creates **Ready-to-copy** alongside the scripts.

## MSFS Addons Linker and RC versions

Use the aircraft folder in your add-on library as input. The input folder may have any name. If Linker uses a different name in Community, select the aircraft link as it appears in Community so that the generated dependency matches. The builder reads through the link and writes the output beside build.py. Keep the builder outside the library and Community.

Copy both output folders into your add-on library, enable them and the base aircraft in Linker, and verify that all three appear in Community. To uninstall, disable both Frosty154 links and move the two generated folders out of the library. Do not also install direct copies.

The required **0.10.0** is the package_version in the aircraft manifest.json. RC numbers label releases separately. A matching version is necessary but does not guarantee identical model geometry. [RC-43](https://github.com/tcplanes/Tu154M-fs/releases/tag/RC-43-MSFS) is an upstream release label. Compatibility with that specific archive and live Addons Linker operation have not been independently verified. Rebuild after a compatible aircraft update. Do not edit the base manifest to bypass the check.

## Direct installation without Linker

Copy just these two folders from **Ready-to-copy** directly into Community.

~~~text
Community/
  iki-frosty154-efb/
    manifest.json
    layout.json
  zz-iki-frosty154/
    manifest.json
    layout.json
~~~

Move any earlier copies outside Community before copying. Never merge them. Do not copy the source folder or the Ready-to-copy parent. Start MSFS, load the Tu-154M and open **Frosty154** on the EFB. Try manual snow, then select **Follow weather** for automatic effects.

## Remove or rebuild

Close MSFS and move only the two folders listed above out of Community. Leave the TCPlanes aircraft in place. To rebuild, move the previous Ready-to-copy folder elsewhere first. Recheck compatibility after aircraft updates.

## Review the code

Start with **build.py** for local staging and **packages.py** for model discovery and verification. **surfaces.py**, **powder.py**, **beads.py**, **runoff.py** and **blade.py** generate visual layers. **binding.py** generates visibility rules. **Frosty154.js** runs in the simulator EFB. The KTX2 files and their JSON metadata are visual assets.

The original aircraft is not included. Generated packages contain aircraft data and are intended for your own installation. Share this repository link instead of redistributing the generated files.

Concept and creation by Irakli Bazadze (IKI_SIMOPS). Developed with assistance from ChatGPT (OpenAI). Independent community project.

