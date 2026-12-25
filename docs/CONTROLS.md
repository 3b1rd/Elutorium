# Controls

The notched number on the right shows the position of the active tab. Select it to turn the same toolbar into a one-line tab picker. Only one candidate title is rendered at a time. The page underneath stays active while you browse titles, so passing a sleeping tab does not wake it.

| Action | Control |
| --- | --- |
| Open or dismiss the reel | Number button or Alt+T |
| Browse titles | Left / Right, wheel on the dial or title, or horizontal drag |
| Go to the candidate | Press the title or hit Enter while it has focus |
| Cancel a selection | Esc or the leftmost × |
| Create a home tab | + in the reel or Ctrl+T |
| Unload a background tab | Select its title with the arrows, then press the crescent |
| Close the candidate | Pink ×, disabled for the last tab |
| Close the active tab | Ctrl+W |
| Open a private window | Eclipse on the reel or Ctrl+Shift+P |
| Close a private window | Circled × on the mint bar or Ctrl+Shift+W |
| Focus the address field | Ctrl+L |
| Back, forward, home, reload | Alt+Left, Alt+Right, Alt+Home, Ctrl+R |

The reel uses a fixed set of browser-chrome controls and a reference to one candidate. It reads Gecko's visible tab list on demand. It keeps no screenshot cache, separate tab list or polling timer. Gecko still owns its underlying tab elements and browsing contexts. Hiding the native tab strip alone does not unload pages.

The crescent asks Gecko to flush session state and discard the selected background browser without forcing it. Active, pinned, busy, already unloaded, audible and sharing tabs are excluded. Gecko can also refuse the request. A moon beside the title marks a pending tab. Selecting it restores the page, which can require a network request. Save unsent work first. Page scripts and in-memory application state may be lost. 

## Veil

The eclipse opens a native Gecko private window. **P1**, **P2** and the mint toolbar identify private tabs. Use the tab dial to switch within this window. Close all private windows to end the session. A link to the Veil page alone does not turn on private browsing.

Private windows still share a session with each other. Downloads and bookmarks can remain on disk. Search providers receive your queries, and websites and network operators can still observe traffic. Veil does not change your IP address.

Private windows share a dedicated search worker that stops after 10 idle seconds or when the last Veil window closes. Switching between normal and private queries replaces the worker immediately. Private temporary files live in `/dev/shm`. Private search requires writable shared memory. The extra startup can make these searches slower. The launcher suppresses worker output for private searches. A crash can leave temporary files behind and operating system swap can still be used.

## uBlock Origin

The shield in the top bar switches blocking on or off for the entire profile. The first click downloads the signed [uBlock Origin extension](https://addons.mozilla.org/firefox/addon/ublock-origin/) from Mozilla. It can read and modify web pages to filter requests. Green means active, gray means off and red indicates a failure. Click again to retry. Gecko remembers the extension state. Reload an open page if needed. The switch is only shown in normal windows. Veil does not grant the extension private access.
