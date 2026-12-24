# Elutorium v0.9.5

- Rebuild both Gecko targets against Debian 12 development libraries.
- Reject Gecko binaries requiring glibc above 2.36 when packaging DEBs.
- Retain previous SDK snapshots during activation.

Experimental Linux release by 3b1rd for x86_64 and AArch64.

- Build RPM, DEB and Flatpak from exported Gecko 153.9.0 engines with one command.
- Install missing packaging tools through DNF on Fedora. Other distributions report missing dependencies.
- Bundle SearXNG, CPython and the local Gecko engine. The launcher never downloads Firefox.
- Skip standalone DevTools client language packs when exporting server-only builds.

## Flatpak runtime

Both architectures use Fedora Platform f45 for continuity. Push packaging/fedora.flatpakrepo to the public GitHub repository before packaging. A clean checkout with a GitHub origin embeds a commit-pinned runtime descriptor URL. ZIP builds default to https://raw.githubusercontent.com/3b1rd/Elutorium/main/packaging/fedora.flatpakrepo. Set ELUTORIUM_RUNTIME_REPO to override this URL. The build checks the published file before packaging. Publish the helper for clients that cannot resolve OCI remotes automatically. Installation may prompt for approval. Verify both new engines on target systems before publishing.

## Release verification

Run `bash package.sh all` from the extracted source tree with both SDK exports present. Upload the six files printed by the script and build/SHA256SUMS together. Verify with `sha256sum -c SHA256SUMS` in the directory containing all six downloaded files.

These packages are unsigned. Test startup, search, history and graphics on each target before promoting a release. Fedora builds may require newer system libraries. Flatpak uses Fedora Platform f45 and a separate profile. A host rejecting cross-architecture Flatpak export requires a matching builder. Automatic browser updates are disabled.
