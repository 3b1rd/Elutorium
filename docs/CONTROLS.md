# Controls

The notched number on the right shows the position of the active tab. Select it to turn the same toolbar into a one-line tab picker. Only one candidate title is rendered at a time. The page underneath stays active while you browse titles, so passing a sleeping tab does not wake it.

| Action | Control |
| --- | --- |
| Open or dismiss the reel | Number button or Alt+T |
| Browse titles | Left / Right, wheel on the dial or title, or horizontal drag |
| Go to the candidate | Press the title or hit Enter while it has focus |
| Cancel a selection | Esc or the leftmost × |
| Create a home tab | + in the reel or Ctrl+T or N in the reel |
| Select a visible tab by position | Alt+1 through Alt+9 |
| Return to the previous active tab | Ctrl+Shift+Space |
| Hibernate eligible background tabs | Ctrl+Shift+H |
| Show the latest download in this mode | Ctrl+Shift+Y |
| First or last title | Home or End in the reel |
| Unload a background tab | Select its title with the arrows, then press the crescent or S |
| Close the candidate | Delete or pink ×. Closing the last tab closes its window. Closing the last window exits Elutorium. |
| Restore a tab | Ctrl+Shift+T or hold + for 580 ms |
| Bypass the cache | Hold Home for 580 ms |
| Change tabs | Swipe horizontally on the address field |
| Navigate back or forward | Swipe inward from the left or right edge |
| Close the active tab | Ctrl+W |
| Open a private window | Eclipse on the reel or Ctrl+Shift+P or P in the normal reel |
| Close a private window | Lavender exit arrow on the mint bar or in the private reel, P in the private reel or Ctrl+Shift+W |
| Focus the address field | Ctrl+L or Ctrl+K |
| Search selected text in a new tab | Right-click the selection and choose Search in Elutorium or Search in Veil |
| Back, forward, home, reload | Alt+Left, Alt+Right, Alt+Home, Ctrl+R |

The reel uses a fixed set of browser-chrome controls and a reference to one candidate. It reads Gecko's visible tab list on demand. It keeps no screenshot cache, separate tab list or preview refresh timer. Gecko still owns its underlying tab elements and browsing contexts. Hiding the native tab strip alone does not unload pages.

## Pulse

The lower corner shows one download at a time. Tap the counter to cycle through transfers. Pause is available when Gecko can retain partial data. A server may restart the transfer if it does not support byte ranges. Cancel removes the partial file. After success, Open and Folder use Gecko's file handling. Completed notifications disappear after six seconds. Use Ctrl+J for the native downloads list if needed.

Select the progress line to collapse or expand Pulse. With several active downloads, Pulse shows their combined speed. Ctrl+Shift+Y reveals the latest available transfer without opening a file. Gecko handles exit warnings for active transfers. When a size is known and the destination reports available space, Pulse can stop a transfer that will not fit. Space is not reserved.

After restart, Gecko can resume eligible normal transfers or offer Resume for a retained partial file. This depends on the server and the original destination. Veil has no cross-session download queue.

RPM and DEB use the Downloads directory by default. Flatpak uses a system file picker through the desktop portal. A private window only displays private downloads. Saved files remain on disk when Veil closes.

## Addresses and search

Addresses default to HTTPS. Use `http://` for plain HTTP services. Prefix address-like text with `? ` to search for it instead. Select the connection label for site permissions. **TLS!** indicates that Gecko could not confirm a clean HTTPS connection.

## Recent pages and touch

Type two characters in the normal address field. Use the arrow keys and Enter to open a match, or Esc to dismiss. Matching reads at most 100 recent visible Places records. No text goes to a suggestion service. Veil never reads these suggestions.

Each normal window keeps five recently closed HTTP or HTTPS addresses in memory. Veil windows share a separate five-address stack until the last private window closes. Restoring opens the address again without form state or scroll position. Closing a normal window clears its stack.

Start an edge gesture within 18 CSS pixels and move at least 55 pixels horizontally in under 700 ms. Touch handling depends on the compositor and device. Keyboard and toolbar controls remain available.

## Hibernate

The delay for eligible background tabs follows available memory.

| Available memory | Delay |
| --- | ---: |
| Above 2 GiB | 5 minutes |
| 1–2 GiB | 2 minutes |
| 512 MiB to below 1 GiB | 45 seconds |
| Below 512 MiB | 15 seconds |

The memory budget is sampled while a window has background candidates. The delay is a target, not a guarantee. A low-memory notification can trigger an earlier attempt on the oldest eligible tab in each window. One timer per window tracks deadlines. The checks skip changed standard form fields, editable regions, playing media and tabs with unload handlers. Checkboxes and radio buttons are checked against their initial checked state. Standalone unnamed menu toggles can sleep even when open. Active downloads pause hibernation across windows of the same privacy mode. Custom widgets can hold changes that these checks cannot detect.

Gecko keeps the URL, title and available scroll state. Reloading a dynamic page may change the scroll position.

The crescent asks Gecko to flush session state and discard the selected background browser without forcing it. Active, pinned, busy, already unloaded, audible and sharing tabs are excluded. Gecko can also refuse the request. A moon beside the title marks a pending tab. Selecting it restores the page, which can require a network request. Save unsent work first. Page scripts and in-memory application state may be lost. 

## Veil

The eclipse opens a native Gecko private window. **P1**, **P2** and the mint toolbar identify private tabs. Use the tab dial to switch within this window. Close all private windows to end the session. A link to the Veil page alone does not turn on private browsing.

Private windows still share a session with each other. Downloads and bookmarks can remain on disk. Search providers receive your queries, and websites and network operators can still observe traffic. Veil does not change your IP address.

Private windows share a dedicated search worker that stops after 10 idle seconds or when the last Veil window closes. Switching between normal and private queries replaces the worker immediately. Private temporary files live in `/dev/shm`. Private search requires writable shared memory. The extra startup can make these searches slower. The launcher suppresses worker output for private searches. A crash can leave temporary files behind and operating system swap can still be used.

## uBlock Origin

Right-click the shield to open the uBlock Origin dashboard. If it is already open in the current window, Elutorium selects that tab. Right-clicking leaves the blocking state unchanged. Install or enable the extension with a left-click first.

The shield in the top bar switches blocking on or off for the entire profile. The first click downloads the signed [uBlock Origin extension](https://addons.mozilla.org/firefox/addon/ublock-origin/) from Mozilla. It can read and modify web pages to filter requests. Green means active, gray means off and red indicates a failure. Click again to retry. Gecko remembers the extension state. Reload an open page if needed. The switch is only shown in normal windows. Veil does not grant the extension private access.

## Crash recovery

Run `ELUTORIUM_RESTORE=1 elutorium` on both the original and recovery launches to enable Gecko crash recovery. For Flatpak use `flatpak run --env=ELUTORIUM_RESTORE=1 io.elutorium.Browser`. Normal background tabs load on demand. Recovery depends on the most recent session checkpoint and may lose recent changes. Private windows are excluded. Clean exits still start at home.

## Drift shortcuts

- **Ctrl+Shift+M** toggles Focus Mode on secure pages and the local home page. Double-click empty toolbar space or the thin strip to toggle it. Ctrl+L temporarily reveals the address. Switching origins or tabs restores the bar.
- **Ctrl+F** replaces the address field with Find. Use Enter or Shift+Enter to move between matches and Esc to exit.
- **Copy clean link** appears in a link's context menu when known tracking parameters can be removed. Use ordinary Copy Link for signed URLs.
- Hold the crescent for 580 ms on an eligible background tab to protect it from Hibernate. Hold again to allow unloading. Protection lasts for the tab's lifetime. Restored tabs get a 30-second automatic grace period.
- The toolbar reduces spacing on narrow displays and hides secondary controls while editing the address.
