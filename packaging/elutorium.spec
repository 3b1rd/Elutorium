Name: elutorium
Version: 1.1.7
Release: 1
Summary: Minimal dark Gecko browser with local search
License: MPL-2.0 AND AGPL-3.0-or-later
ExclusiveArch: x86_64 aarch64
Requires: libnotify, gtk3, glibc >= %{engine_glibc}, libstdc++, alsa-lib, libXt, libX11, libXcomposite, libXrandr, libXdamage, libXfixes, libXcursor, libXi, libXext, libxcb, libxkbcommon, libdrm, mesa-libgbm, ca-certificates, fontconfig, freetype, nss
AutoReqProv: no

%description
Elutorium includes the locally compiled Gecko engine and SearXNG.
The search worker includes its own Python runtime.

%install
cd "%{_sourcedir}"
bash tools/stage.sh "%{buildroot}" "%{_target_cpu}"

%files
/usr/lib/elutorium
/usr/bin/elutorium
/usr/share/applications/io.elutorium.Browser.desktop
/usr/share/icons/hicolor/scalable/apps/elutorium.svg
/usr/share/doc/elutorium
