<h1 align="center"><img src="docs/elutorium.svg" width="900" alt="Elutorium"></h1>

<p align="center"><strong>A compact Linux browser for cyberdecks and handhelds.</strong><br>
Gecko · Local SearXNG · Dark by default</p>

<p align="center"><a href="https://github.com/3b1rd/Elutorium/releases/latest"><strong>Download</strong></a>　·　<a href="docs/SCREENSHOTS.md">Screenshots</a>　·　<a href="BENCHMARKS.md">Benchmarks</a>　·　<a href="docs/CONTROLS.md">Controls</a>　·　<a href="docs/BUILD.md">Build from source</a></p>

## One bar, two modes

**Tab reel** · Tap the number to turn the toolbar into a tab picker. Drag sideways or scroll through titles, then tap to switch. A moon marks a sleeping tab.

**Hibernate** · Eligible background tabs sleep after five minutes or sooner under memory pressure. Select a title to wake it.

**Veil** · Tap the eclipse on the reel or press **Ctrl+Shift+P**. A mint toolbar and **P1** mark your private window. Close all private windows to end the session. Veil releases its search worker after 10 idle seconds.

**Search** · Press **Ctrl+K** to focus the address field or right-click selected text to search in a new tab. SearXNG starts on demand and sends queries to external providers. The shield in normal windows toggles optional uBlock Origin.

## Platform support

<table>
  <thead>
    <tr>
      <th align="left" width="350">Platform</th>
      <th align="center" width="180">x86_64</th>
      <th align="center" width="180">ARM64</th>
      <th align="left" width="250">Package</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td>Fedora</td>
      <td align="center">✅</td>
      <td align="center">✅</td>
      <td>RPM</td>
    </tr>
    <tr>
      <td>Debian / Ubuntu</td>
      <td align="center">✅</td>
      <td align="center">✅</td>
      <td>DEB</td>
    </tr>
    <tr>
      <td>Linux with Flatpak</td>
      <td align="center">✅</td>
      <td align="center">✅</td>
      <td>Flatpak</td>
    </tr>
    <tr>
      <td>Windows</td>
      <td align="center">❌</td>
      <td align="center">❌</td>
      <td>—</td>
    </tr>
    <tr>
      <td>macOS</td>
      <td align="center">❌</td>
      <td align="center">❌</td>
      <td>—</td>
    </tr>
  </tbody>
</table>

## Install

Download the matching package from [Releases](https://github.com/3b1rd/Elutorium/releases). Run one command from your download folder.

**Fedora**

```bash
sudo dnf install ./elutorium-1.1.6-1.$(uname -m).rpm
```

**Debian / Ubuntu**

```bash
sudo apt install ./elutorium_1.1.6-1_$(dpkg --print-architecture).deb
```

**Flatpak**

```bash
flatpak install --user ./elutorium-1.1.6.$(uname -m).flatpak
```

If Fedora Platform f45 is missing, download `install-flatpak.sh` next to the bundle and run `bash install-flatpak.sh`.

> [!NOTE]
Right-click **Home** to check GitHub for a release and optionally enable daily startup checks. Veil skips these requests. Updates are installed manually. For releases with a signed checksum file, [verify it before installation](docs/BUILD.md#release-signatures).

The address bar and home page use HTTPS by default. Include `http://` for plain HTTP services. Prefix a query with `? ` to explicitly search for address-like text. Click the connection label to open site permissions. **TLS!** means Gecko has not confirmed a clean HTTPS connection.

> Private browsing keeps visits out of local history. Downloads and bookmarks can remain, and sites can still see your IP address.

[Keyboard shortcuts and privacy](docs/CONTROLS.md) · [Build guide](docs/BUILD.md) · [Internals](docs/INTERNALS.md) · [Earlier measurements](bench/README.md)

---

Developed by [3b1rd](https://github.com/3b1rd) · [MPL 2.0](LICENSE)
