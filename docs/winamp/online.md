# Internet radio, services, podcasts and downloads

[Inventory and delivery order](README.md) · [Shortcut map](shortcuts.md)

The original service catalog changed with ownership, region and installed components. These entries describe the documented desktop workflows. No historical endpoint, directory size or subscription provider is assumed to be available today. Test new online features with local fixtures before using any external provider.

Check the Linux side in [`radio.py`](../../radio.py), [`playlists.py`](../../playlists.py), [`media.py`](../../media.py), [`player.py`](../../player.py), [`desktop.py`](../../desktop.py), [`soak_stream.py`](../../soak_stream.py).

## Radio and live media

Directory search and direct playback are separate. LinxAmp supports direct web streams, offline station lists and its own recovery policy. See [Online Services guide](https://www.meggamusic.co.uk/winamp/docs/help/Online_Services.htm) and [Winamp’s Windows guide](https://support.winamp.com/winamp-desktop-player-for-windows).

| ID | Winamp behavior | LinuxWinamp 0.2.0 | Status | Plan | Acceptance check |
| --- | --- | --- | --- | --- | --- |
| RADIO-01 | Play a station by URL | Ctrl+L accepts HTTP and HTTPS. | Available | Keep | Play a local ICY stream, a plain HTTP file and a live manifest. Reject an invalid host. |
| RADIO-02 | Load station lists | M3U, M3U8, PLS and supported XML lists preserve station labels. | Available | Keep | Import a list while offline and verify zero requests. Select a station to make the first request. |
| RADIO-03 | Display current station and track details | ICY metadata updates name, genre, artist and title when supplied. | Available | Keep | Send two titles, then a blank reset. Check the queue label and desktop metadata independently. |
| RADIO-04 | Keep a station for later | Favorites and named playlists store locations. | Linux | Keep | Favorite a playing station, switch away and reopen after restart without losing the label. |
| RADIO-05 | Find stations in a saved collection | Offline search, country selection, format and bitrate columns use saved labels. | Linux | Keep | Filter country and phrase together, enqueue results and confirm the full list survives. |
| RADIO-06 | Browse a live SHOUTcast directory | No directory client is included. | Missing | Next | Use an authorized directory adapter with paging, caching, network errors and an offline state. |
| RADIO-07 | Search live stations, artists, genres or current titles | Local station text is searchable. There is no live provider query. | Missing | Next | Match a genre and now-playing artist. Cancel an old response when a new search starts. |
| RADIO-08 | Filter or sort listings by genre, quality, type and listener count | Static format and bitrate fields cover only part of the listing data. | Missing | Next | Combine a genre with a bitrate range. Sort numeric listener counts and keep unknown values distinct. |
| RADIO-09 | Remember the last directory view and tune search behavior | Search settings for online sources are absent. | Missing | Later | Restore a genre and phrase on request. Test type-as-you-go and explicit-submit modes. |
| RADIO-10 | Choose Play, Enqueue, Bookmark or Menu per gesture | Context actions exist with a global enqueue preference. No separate station bindings. | Partial | Later | Test double-click, right-click, Enter and Shift+Enter independently. |
| RADIO-11 | Control stream buffering and reconnect behavior | LinuxWinamp has bounded stalls, backoff and an enable switch. Plugin buffer tuning is absent. | Partial | Later | Interrupt ICY and HLS, honor retry hints, pause and then stop before a retry. Check no new requests after cancellation. |
| RADIO-12 | Play live or on-demand web video | HLS can use playbin3 and hlsdemux2. This is a Linux playback path. | Linux | Keep | Use moving and finite manifests with and without a filename suffix. Only stalled live output should reconnect. |
| RADIO-13 | Use other historical streaming protocols | No explicit MMS, RTSP or RTMP input route is offered. | Missing | Study | Inventory protocol and plugin availability before exposing schemes. Validate unsupported URLs without starting another program. |

## Online Services and browser history

Winamp’s guide records a change to the original service gallery after 2014. The 5.6 and 5.9 comparison distinguishes an integrated browser from the narrower Media Monitor feature. See [Online Services guide](https://www.meggamusic.co.uk/winamp/docs/help/Online_Services.htm) and [Winamp’s Windows guide](https://support.winamp.com/winamp-desktop-player-for-windows).

| ID | Winamp behavior | LinuxWinamp 0.2.0 | Status | Plan | Acceptance check |
| --- | --- | --- | --- | --- | --- |
| WEB-01 | Browse the original services gallery and manage subscriptions | No legacy gallery account or catalog is integrated. | Missing | Archive | Document historical availability and keep local media independent of the gallery. |
| WEB-02 | Add a custom online service | No service container or manifest manager. | Missing | Study | Define a limited integration type with an origin, permissions, removal and offline behavior before accepting third-party content. |
| WEB-03 | Browse SHOUTcast TV or the old music video listings | There is no integrated TV catalog. | Missing | Archive | Keep direct playback of an authorized video URL separate from any historical station provider. |
| WEB-04 | Use an integrated browser with bookmarks and navigation | There is no embedded service browser. | Missing | Archive | Record the old navigation workflow. Any external link should open only after a user action. |
| WEB-05 | Find playable media on a page using Bento Media Monitor | There is no web page monitor. | Missing | Study | Evaluate explicit user selection of ordinary public media links on a controlled fixture without exposing browsing history. |
| WEB-06 | Look up the current artist, song, album or lyrics in Now Playing | Local details exist. The historic online view and search provider are absent. | Missing | Archive | Keep local metadata usable offline. Treat external artist or lyrics integrations as separate provider decisions. |
| WEB-07 | Use a catalog to recommend more tracks or generate a matching playlist | No former recommendation service is contacted. | Missing | Archive | Assess a local similarity feature separately from historical service compatibility. |
| WEB-08 | Browse historic stores and branded services | AOL, CBS and 7digital integrations are absent. | Missing | Archive | Document their release context. Avoid displaying dead or unverified links as working services. |
| WEB-09 | Cache service pages and tune listing layout | No service cache or automatic panel resizing option. | Missing | Later | Expire cached entries on time, clear them on request and preserve user column sizes. |
| WEB-10 | Restrict listings by content rating | There is no provider rating filter. | Missing | Study | Use only explicit provider labels, handle unknowns and keep these labels separate from star ratings. |

## Later service integrations and permissions

The 5.9.2 release notes identify Fanzone and Hotmix. These are service decisions independent of playing a media file. See [5.9.2 and 5.9.1 changes](https://www.techspot.com/downloads/3-winamp-full.html) and [Online Services guide](https://www.meggamusic.co.uk/winamp/docs/help/Online_Services.htm).

| ID | Winamp behavior | LinuxWinamp 0.2.0 | Status | Plan | Acceptance check |
| --- | --- | --- | --- | --- | --- |
| PROVIDER-01 | Open Winamp Fanzone from the library | No first-party service client or login. | Missing | Study | Confirm an authorized integration path and user demand before planning a client. |
| PROVIDER-02 | Access Hotmix Radio from the library | No dedicated Hotmix module. | Missing | Study | Keep a direct stream URL and an authenticated catalog as distinct workflows. |
| PROVIDER-03 | Allow, deny, remember and revoke each service’s rights | There is no browser-to-player bridge. | Missing | Study | Deny by default and verify that an approval cannot be reused by an unrelated origin. |
| PROVIDER-04 | Authorize playback commands, events and current-track access separately | Only local desktop controls exist. | Missing | Study | Test a controller with transport access but no track data or event subscription. |
| PROVIDER-05 | Authorize queue, item and saved-playlist access | Remote service access is absent. | Missing | Study | Disallow changes and reads without the corresponding choice. Revoke access without a restart. |
| PROVIDER-06 | Authorize bookmark additions, subscriptions and metadata | No web-originated writes are accepted. | Missing | Study | Preview the destination and preserve all local state after a denial. |
| PROVIDER-07 | Authorize history, media library, supported types, application and skin details | No such web permissions are exported. | Missing | Study | Withhold personal paths and history unless separately and explicitly allowed. Test revocation. |
| PROVIDER-08 | Authorize a service to open another website | No shared browser host exists. | Missing | Study | Show the destination. Cancel without opening a browser or leaving playback. |

## Podcasts and downloads

### Subscribe and listen in LinxAmp

In Modern Silver, choose **Play → Podcasts**. In the regular and Classic layouts, choose **Podcasts** in the main menu. Select **Subscribe…** and enter an HTTP or HTTPS address for an RSS or Atom feed. LinxAmp lists audio and video enclosures in feed order and keeps the first occurrence of each episode ID. Select one or more episodes and choose **Play** to replace the queue or **Enqueue** to append them. The player prefers a downloaded copy when available. It remembers positions from five seconds into an episode of at least a minute and discards positions in the final ten seconds. A shorter replacement cannot cause a seek beyond its end.

**Refresh** checks one subscription. **Refresh all** checks every subscription. Startup refresh and periodic checks are off by default. You can enable either independently, with intervals of one hour, six hours or a day. A failed check leaves the saved list available. **Rename** changes your local subscription label.

### Download episodes

1. Use **Download folder…** to select a writable folder, or keep the default `~/Music/Podcasts`. Equal titles get numbered filenames. Reconnect a missing device before retrying a transfer.
2. Select episodes and choose **Download**. Each feed starts in **Manual only** mode. To opt in to automatic downloads, select the latest 1, 2, 3 or 5 episodes for that feed. LinxAmp checks the current list immediately and checks again after a successful refresh. This setting leaves older downloads in place.
3. In **Downloads**, select transfers to cancel or retry. A transfer with no declared size shows the number of bytes received. An interrupted download can be retried from the beginning after restart. **Open folder** reveals the containing directory.
4. **Remove from history** leaves the file on disk. Removing a subscription keeps both its completed downloads and their history. To download an episode again after removing its history entry, select it in **Episodes** and choose **Download**.

The [loopback checks](../../test_podcasts.py) use a private feed and generated audio. The comparison below describes the historical 0.2.0 baseline.

See [Winamp’s Windows guide](https://support.winamp.com/winamp-desktop-player-for-windows) and [Library Preferences](https://www.meggamusic.co.uk/winamp/docs/help/Library_Preferences.htm).

| ID | Winamp behavior | LinuxWinamp 0.2.0 | Status | Plan | Acceptance check |
| --- | --- | --- | --- | --- | --- |
| POD-01 | Subscribe directly to a podcast feed | A URL plays media. It does not create an RSS subscription. | Missing | Next | Load a local feed with Unicode titles and duplicate episode identifiers. Add the subscription once. |
| POD-02 | Manage subscriptions and view episodes | No subscription store or episode view. | Missing | Next | Add, rename, refresh and remove a feed while preserving previously saved downloads by default. |
| POD-03 | Play or enqueue audio and video episodes | Direct media URLs work outside a subscription. | Missing | Next | Play one episode, enqueue another and preserve feed order and episode metadata. |
| POD-04 | Refresh on launch, on demand or periodically | No feed refresh worker. | Missing | Next | Simulate an offline launch, a conditional response and a changed feed. Avoid duplicate downloads and overlapping refreshes. |
| POD-05 | Download recent episodes automatically | No retention or automatic download preference. | Missing | Next | Offer manual only and the latest 1, 2, 3 or 5 episodes. Test a new feed and an existing subscription. |
| POD-06 | Choose where downloads are stored | No podcast directory setting. | Missing | Next | Use a writable destination, disambiguate equal titles and recover from an unavailable mount. |
| POD-07 | Show active transfers and download history | There is no persistent transfer list. | Missing | Next | Show progress with and without a known size. Cancel several selected transfers, retry one and survive restart. |
| POD-08 | Manage completed downloads | Downloaded files can only be opened as ordinary media. | Missing | Next | Play, enqueue, show the file and remove a history entry independently from deleting a local file. |
| POD-09 | Browse podcast categories, search and subscribe from a directory | There is no podcast directory provider. | Missing | Study | Use a controlled catalog with pagination. A missing provider must leave manual feeds working. |
| POD-10 | Choose a replacement directory service | No provider configuration. | Missing | Study | Switch the selected directory without losing subscriptions or downloading anything automatically. |
| POD-11 | Submit a feed to the historic directory | No publisher submission service. | Missing | Archive | Document separately from local feed subscription. Avoid submitting URLs on a listener’s behalf. |

### Radio regression checks

The [player’s policy](../../README.md#internet-radio) permits three retries, normally after 1, 2 and 4 seconds, and a 12-second lack-of-progress timeout. A server hint may extend a wait. Test interrupted connections, a stalled connection, increasing buffering, a permanent response, a long pause and a normal finite end. Verify that Stop, a user-selected replacement and turning reconnect off cancel pending work.

Use the bundled loopback tests for ICY and HLS. Count failed HTTP requests separately from actual playback interruptions. An HLS downloader can recover a segment or manifest internally without a new player session. Track changes must also clear old station metadata and retain the saved label.
