# Install Elutorium 1.1.7

Choose one format from [GitHub Releases](https://github.com/3b1rd/Elutorium/releases). Look for x86_64 or amd64 on an Intel or AMD PC, and aarch64 or arm64 on a 64-bit ARM device. Check with `uname -m` if unsure.

[Verify the signed checksums](BUILD.md#release-signatures) before installing. Run the command for your package in the directory where you saved it.

## Fedora

```bash
sudo dnf install ./elutorium-1.1.7-1.$(uname -m).rpm
```

## Debian and Ubuntu

```bash
sudo apt install ./elutorium_1.1.7-1_$(dpkg --print-architecture).deb
```

## Flatpak

```bash
flatpak install --user ./elutorium-1.1.7.$(uname -m).flatpak
```

The bundle points to Fedora Platform f45. If your installer cannot resolve the runtime, save [install-flatpak.sh](../install-flatpak.sh) beside the matching bundle. The helper adds the Fedora remote for your user account and installs the runtime if needed.

```bash
bash install-flatpak.sh
```

## Updates

Right-click **Home** in a regular window to check GitHub for updates or enable daily checks. Veil skips these requests. Install new releases manually.

[Controls](CONTROLS.md) · [Back to README](../README.md)
