# Controls

The notched number on the right shows the position of the active tab. Select it to turn the same toolbar into a one-line tab picker. Only one candidate title is rendered at a time. The page underneath stays active while you browse titles, so passing a sleeping tab does not wake it.

| Action | Control |
| --- | --- |
| Open or dismiss the reel | Number button or Alt+T |
| Browse titles | Left / Right, wheel on the dial or title, or horizontal drag |
| Go to the candidate | Press the title or hit Enter while it has focus |
| Cancel a selection | Esc or the leftmost × |
| Create a home tab | + in the reel or Ctrl+T or N in the reel |
| First or last title | Home or End in the reel |
| Unload a background tab | Select its title with the arrows, then press the crescent or S |
| Close the candidate | Delete or pink ×. Closing the last tab closes its window. Closing the last window exits Elutorium. |
| Close the active tab | Ctrl+W |
| Open a private window | Eclipse on the reel or Ctrl+Shift+P or P in the normal reel |
| Close a private window | Lavender exit arrow on the mint bar or in the private reel or Ctrl+Shift+W |
| Focus the address field | Ctrl+L or Ctrl+K |
| Search selected text in a new tab | Right-click the selection and choose Search in Elutorium or Search in Veil |
| Back, forward, home, reload | Alt+Left, Alt+Right, Alt+Home, Ctrl+R |

The reel uses a fixed set of browser-chrome controls and a reference to one candidate. It reads Gecko's visible tab list on demand. It keeps no screenshot cache, separate tab list or polling timer. Gecko still owns its underlying tab elements and browsing contexts. Hiding the native tab strip alone does not unload pages.

## Hibernate

After five minutes in the background, eligible HTTP and HTTPS tabs can go to sleep. A low-memory notification can trigger an earlier attempt on the oldest eligible tab in each window. One timer per window tracks deadlines. The checks skip changed standard form fields, editable regions, playing media and tabs with unload handlers. Checkboxes and radio buttons are checked against their initial checked state. Standalone unnamed menu toggles can sleep even when open. Active downloads pause hibernation across windows of the same privacy mode. Custom widgets can hold changes that these checks cannot detect.

Gecko keeps the URL, title and available scroll state. Reloading a dynamic page may change the scroll position.

The crescent asks Gecko to flush session state and discard the selected background browser without forcing it. Active, pinned, busy, already unloaded, audible and sharing tabs are excluded. Gecko can also refuse the request. A moon beside the title marks a pending tab. Selecting it restores the page, which can require a network request. Save unsent work first. Page scripts and in-memory application state may be lost. 

## Veil

The eclipse opens a native Gecko private window. **P1**, **P2** and the mint toolbar identify private tabs. Use the tab dial to switch within this window. Close all private windows to end the session. A link to the Veil page alone does not turn on private browsing.

Private windows still share a session with each other. Downloads and bookmarks can remain on disk. Search providers receive your queries, and websites and network operators can still observe traffic. Veil does not change your IP address.

Private windows share a dedicated search worker that stops after 10 idle seconds or when the last Veil window closes. Switching between normal and private queries replaces the worker immediately. Private temporary files live in `/dev/shm`. Private search requires writable shared memory. The extra startup can make these searches slower. The launcher suppresses worker output for private searches. A crash can leave temporary files behind and operating system swap can still be used.

## uBlock Origin

The shield in the top bar switches blocking on or off for the entire profile. The first click downloads the signed [uBlock Origin extension](https://addons.mozilla.org/firefox/addon/ublock-origin/) from Mozilla. It can read and modify web pages to filter requests. Green means active, gray means off and red indicates a failure. Click again to retry. Gecko remembers the extension state. Reload an open page if needed. The switch is only shown in normal windows. Veil does not grant the extension private access.
