# Install Elutorium 1.2.1

[**Download from GitHub Releases**](https://github.com/3b1rd/Elutorium/releases/tag/v1.2.1)

## Platform support

<table width="100%">
  <tr><th align="left" width="540">Platform</th><th width="180">x86_64</th><th width="180">ARM64</th></tr>
  <tr><td><a href="#fedora">Fedora · RPM</a></td><td align="center">✅</td><td align="center">✅</td></tr>
  <tr><td><a href="#debian-and-ubuntu">Debian, Ubuntu · DEB</a></td><td align="center">✅</td><td align="center">✅</td></tr>
  <tr><td><a href="#flatpak">Linux · Flatpak</a></td><td align="center">✅</td><td align="center">✅</td></tr>
  <tr><td>Windows</td><td align="center">❌</td><td align="center">❌</td></tr>
  <tr><td>macOS</td><td align="center">❌</td><td align="center">❌</td></tr>
</table>

Run `uname -m` to check your architecture. For DEB packages, choose `amd64` for `x86_64` or `arm64` for `aarch64`.

[Verify the signed checksums](BUILD.md#release-signatures) before installing. Run the command for your package in the directory where you saved it.

## Fedora

```bash
sudo dnf install ./elutorium-1.2.1-1.$(uname -m).rpm
```

## Debian and Ubuntu

```bash
sudo apt install ./elutorium_1.2.1-1_$(dpkg --print-architecture).deb
```

## Flatpak

```bash
flatpak install --user ./elutorium-1.2.1.$(uname -m).flatpak
```

Both architectures use GNOME Platform 50 from Flathub. If your installer cannot resolve the runtime, save [install-flatpak.sh](../install-flatpak.sh) beside the matching bundle. The helper adds the matching remote for your user account and installs the runtime if needed.

```bash
bash install-flatpak.sh
```

## Updates

Right-click **Home** in a regular window to check GitHub for updates or enable daily checks. Veil skips these requests. Install new releases manually.

[Controls](CONTROLS.md) · [Back to README](../README.md)
