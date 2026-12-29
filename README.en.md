# speedy_OAWeather 2.4.6

[Deutsche Anleitung](README.md)

Weather forecasts for Enigma2 using MSN, Open-Meteo or OpenWeatherMap. Use the standalone installer for a first installation or an upgrade. The GitHub update ZIP also restores missing files from the 2.4.5 repository.

## Moon phase in skins

The source `session.speedy_OAWeather` provides the current phase in the selected language via `getMoonPhaseText()`. Labels accept both `moonphase` and `moonphasetext`. Existing XML can use either name. Keep `moonphaseicon` for the image.

```xml
<widget source="session.speedy_OAWeather" render="Label" position="20,20" size="480,40" font="Regular;24">
    <convert type="speedy_OAWeather">moonphase</convert>
</widget>
```

## Requirements

Use a compatible Enigma2 receiver with opkg, Python 3.8 or later, Twisted, Tools.Weatherinfo and working HTTPS certificates. Enigma2 must be installed under `/usr/lib/enigma2/python`. Run commands as root. Do not start another package operation or the plugin updater at the same time.

## Install or update

Copy the supplied `installer.sh` to `/tmp/`. Once the files are available on GitHub, you can also download the installer from master. Compare its SHA-256 digest with the separately obtained release file `SHA256SUMS.txt` before running it.

```sh
wget -O /tmp/installer.sh https://raw.githubusercontent.com/speedy005/speedy_OAWeather/master/installer.sh
sha256sum /tmp/installer.sh
```

Check the version first, then install. Use the same commands for later upgrades.

```sh
sh /tmp/installer.sh check
sh /tmp/installer.sh install
```

The installer reads [version.json on master](https://raw.githubusercontent.com/speedy005/speedy_OAWeather/master/version.json). It validates the package URL and skips equal or older versions. It checks free space on the affected filesystems and verifies the IPK SHA-256 before running opkg. The checksum comes from the same repository and does not provide an independent signature. Restart the Enigma2 GUI after installation. In the weather overview press Menu to choose a service and location. OpenWeatherMap requires a personal API key.

If the repository is unavailable, copy the verified standalone IPK to `/tmp/` and install it directly.

```sh
opkg install /tmp/enigma2-plugin-extensions-speedy-oaweather_2.4.6-r0_all.ipk
```

## Backup and recovery

```sh
sh /tmp/installer.sh backup
sh /tmp/installer.sh restore
```

Both commands work offline. The installer and the plugin's update menu share the latest package backup in `/etc/enigma2/speedy_OAWeather-backups/`. Each new backup replaces the previous one. An upgrade saves the installed package first. If installation or the subsequent file check fails, the installer attempts to restore that backup. A first installation has no previous package to restore. Restart the GUI after recovery.

Settings, API keys, favorites and cache are preserved separately from the package backup. Back up these personal files separately. Modified or incomplete installations can prevent a backup. Check the console for the exact log path under `/tmp/speedy_OAWeather-*.log`. The plugin also includes a copy of the script under `/usr/lib/enigma2/python/Plugins/Extensions/speedy_OAWeather/installer.sh`.

Open **Weather settings → Online update → OK** or use the existing Extensions menu to check for updates, save a backup or restore it. To remove the plugin run `opkg remove enigma2-plugin-extensions-speedy-oaweather` and restart the GUI.

## GitHub files

Apply the GitHub update ZIP to the complete 2.4.5 tree. For an empty directory extract the 2.4.6 FULL ZIP. Verify the merged tree with `sha256sum -c SHA256SUMS`. Keep the IPK in `packages/` and the installer and manifest in the repository root. See COPYING for the GPL-3.0-or-later license.
