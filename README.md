# Frosty154 1.5.5 for MSFS 2024

Visual snow, windshield frost, melting and wiper effects for the TCPlanes native Tu-154M. Flight dynamics are unchanged. GSX Pro is optional for de-icing.

## RC-44 compatibility

This update fixes the "Expected four aircraft models" and "Unsupported model references" installation errors on RC-44. Frosty154 adds windshield effects to the detailed x0 cockpit and preserves the original x1 through x6 models and their switching thresholds. Keep the TCPlanes aircraft enabled. The original files are read only. Other add-ons overriding the same models may conflict.

Installation and file checks passed with RC-44 (d21b2db, manifest 0.10.0). Visuals in a running simulator have not been verified for this release. Leave manifest.json unchanged. Close MSFS and allow at least 1 GB free plus space for backups.

## Manual installation on Windows x64

1. Extract the source ZIP outside Community, your add-on library and the aircraft directory. This edition includes no EXE or MSI. Review the scripts and use 64-bit Python 3.12 or later.
2. In the folder containing build.py, open Terminal and run `py -3 build.py`. Enter the original tu154m-fs-native folder, its library or Community. If an aircraft link has a different name, select the link in Community.
3. Wait for **Verified**. Disable any previous Frosty154 links and move both old packages to a backup outside Community. Copy only **iki-frosty154-efb** and **zz-iki-frosty154** from Ready-to-copy to Community or your physical Addons Linker library. Keep one copy of each. Enable both packages and the base aircraft.
4. Load the aircraft and open Frosty154 on the EFB. Rebuild after a compatible aircraft update. Move the previous Ready-to-copy folder outside the builder first.
5. To remove, close MSFS, disable the links and move both Frosty154 packages out of Community or the library. Keep the original Tu-154M installed.

The optional Frosty154.py GUI requires Tk and is separate from the command-line build. [Installer and release notes](https://github.com/IKI0207/Frosty154/releases/tag/v1.5.5).

Created by Irakli Bazadze (IKI_SIMOPS) with assistance from ChatGPT.
