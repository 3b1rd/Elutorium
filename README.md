<h1 align="center"><img src="docs/elutorium.svg" width="900" alt="Elutorium"></h1>

<p align="center"><strong>A compact Linux browser for cyberdecks and handhelds.</strong><br>
Gecko · Local SearXNG · Dark by default</p>

<p align="center"><a href="https://github.com/3b1rd/Elutorium/releases/latest"><strong>Download</strong></a>　·　<a href="docs/CONTROLS.md">Controls</a>　·　<a href="docs/BUILD.md">Build from source</a></p>

## One bar, two modes

**Tab reel** · Tap the number to turn the toolbar into a tab picker. Drag sideways or scroll through titles, then tap to switch. Use the crescent to put a background tab to sleep.

**Veil** · Tap the eclipse on the reel or press **Ctrl+Shift+P**. A mint toolbar and **P1** mark your private window. Close all private windows to end the session. Veil releases its search worker after 10 idle seconds.

**Search** · Type a URL or a query in the same field. SearXNG starts on demand and sends queries to external providers. The shield in normal windows toggles optional uBlock Origin.

## Platform support

| Platform | x86_64 | ARM64 | Package |
| --- | :---: | :---: | --- |
| Fedora | ✅ | ✅ | RPM |
| Debian / Ubuntu | ✅ | ✅ | DEB |
| Linux with Flatpak | ✅ | ✅ | Flatpak |
| Windows | ❌ | ❌ | — |
| macOS | ❌ | ❌ | — |

## Install

Download the matching package from [Releases](https://github.com/3b1rd/Elutorium/releases). Run one command from your download folder.

**Fedora**

```bash
sudo dnf install ./elutorium-1.1.0-1.$(uname -m).rpm
```

**Debian / Ubuntu**

```bash
sudo apt install ./elutorium_1.1.0-1_$(dpkg --print-architecture).deb
```

**Flatpak**

```bash
flatpak install --user ./elutorium-1.1.0.$(uname -m).flatpak
```

If Fedora Platform f45 is missing, download `install-flatpak.sh` next to the bundle and run `bash install-flatpak.sh`.

> [!NOTE]
> Packages are unsigned. Install updates manually. Private browsing keeps visits out of local history. Downloads and bookmarks can remain, and sites can still see your IP address.

[Keyboard shortcuts and privacy](docs/CONTROLS.md) · [Build guide](docs/BUILD.md) · [Internals](docs/INTERNALS.md) · [Benchmarks](bench/README.md)

---

Developed by [3b1rd](https://github.com/3b1rd) · [MPL 2.0](LICENSE)
