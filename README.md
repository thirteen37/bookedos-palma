<p align="center">
  <img src="branding/wordmark.png" alt="BookedOS" width="420">
</p>
<p align="center"><b>Community Driven Android E-Ink Experience</b></p>
<p align="center">
  <a href="https://bookedos.dev">bookedos.dev</a> &middot;
  <a href="docs/INSTALL.md">Install</a> &middot;
  <a href="docs/UPDATES.md">Updates</a> &middot;
  <a href="docs/BUILD.md">Build</a> &middot;
  <a href="https://ko-fi.com/bookedos">Donate</a> &middot;
  <a href="https://github.com/sponsors/bookedos">Sponsor</a>
</p>

BookedOS is a free, open source Android 17 system for e-ink devices, built on LineageOS. **This repository is BookedOS
for the first Boox Palma**, the phone-sized one with a camera. It is not for the Palma 2 or the Palma 2 Pro: those are
different devices, and the installer refuses them.

It replaces the Palma's stock software with a display engine that owns every screen refresh, a camera that makes real
scans, its own Reader, Notes and Keyboard, and everyday apps drawn for a small black and white page.

**Status: test release.** BookedOS runs on one Palma, installed on its own storage with the installer in this repository.
Read [what has and has not been tried](installer/README.md#not-proven-yet) before you decide to install it.
The installer is on the [releases page](https://github.com/bookedos/bookedos-palma/releases); start with the [install guide](docs/INSTALL.md).

## What is inside

| Part | What it does |
|---|---|
| Display engine | Picks how the screen refreshes for every change, app by app. Auto is the default; Regal, HD and Speed refresh the way Boox's own modes do; Fast, Quality, Page by page and Web are extra. The display chip draws scrolling and video by itself, with grays, and leftovers are cleared when you pause. See [docs/REFRESH.md](docs/REFRESH.md). |
| Camera | Photos upright or on its side, and scans: finds the page, straightens it, cleans it like a flatbed scan, and saves a PDF with searchable text or an EPUB. Everything happens on the device. English text for now. |
| Buttons | Volume up, volume down, the left button and power: what a tap or a hold does, for each. |
| Reader, Notes, Keyboard | An EPUB reader with catalogs and library loans, notes, and a keyboard that redraws only what you typed. |
| Feeds, Weather, Clock, Calculator, Files, Blocker | Everyday apps, laid out for the Palma's narrow screen. |
| E-Ink Settings and Quick Panel | Refresh, light, warmth, buttons and sleep, for the device or per app. |
| Installer | Backs up the whole device first, installs BookedOS, and puts a backup back. It can also set the bootloader's lock mark to unlocked; nobody has tried that on a locked Palma yet. |

There is no Google software in the image, and no Google account is needed.

## Screens

Screenshots from a Palma running a BookedOS test build. The news feeds and the scanned pages are made up.

<table>
  <tr>
    <td align="center"><img src="docs/images/home.png" width="230" alt="Home screen: a line drawing and three apps in the dock"><br><sub>Home</sub></td>
    <td align="center"><img src="docs/images/quick-panel.png" width="230" alt="Quick Panel: light, warmth, refresh choices, rotation and switches"><br><sub>Quick Panel</sub></td>
    <td align="center"><img src="docs/images/eink-settings.png" width="230" alt="E-Ink Settings: brightness, warmth, refresh, buttons and scrolling"><br><sub>E-Ink Settings</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="docs/images/scan-pages.png" width="230" alt="Camera: two scanned pages, cleaned and straightened"><br><sub>Camera, a scan</sub></td>
    <td align="center"><img src="docs/images/scan-text.png" width="230" alt="Camera, Read scan: a scanned page with its picture"><br><sub>Camera, Read scan</sub></td>
    <td align="center"><img src="docs/images/buttons.png" width="230" alt="Buttons: a tap and a hold action for each button"><br><sub>Buttons</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="docs/images/feeds-list.png" width="230" alt="Feeds, Unread: a page of articles with summaries, 1 of 6"><br><sub>Feeds, a list</sub></td>
    <td align="center"><img src="docs/images/feeds-article.png" width="230" alt="Feeds: an article set like a book page, 2 of 5"><br><sub>Feeds, an article</sub></td>
    <td align="center"><img src="docs/images/files.png" width="230" alt="Files: storage, folders, Recent, Bookmarks and Trash"><br><sub>Files</sub></td>
  </tr>
</table>

## Supported devices

| Device | Status |
|---|---|
| Boox Palma, first generation, on Boox firmware 4.2 | Test release |
| Boox Palma 2, Palma 2 Pro | Not supported: different hardware |

## Install

Read [docs/INSTALL.md](docs/INSTALL.md) all the way through first. In short: download the installer from the
[releases page](https://github.com/bookedos/bookedos-palma/releases), let it check and back up the Palma, then choose
Install BookedOS. Installing erases the Palma; the backup is the way back, see [docs/RECOVERY.md](docs/RECOVERY.md).

## Updates

There is no updater on the Palma yet. [docs/UPDATES.md](docs/UPDATES.md) says how a newer version gets onto it.

## Build from source

See [docs/BUILD.md](docs/BUILD.md).

## How this repository is laid out

| Folder | What is in it |
|---|---|
| `installer/` | Check, back up, install, restore, unlock. Python, with its tests and a pretend Palma. |
| `device/palma/` | What makes the shared system fit the Palma: patches to the display engine and apps, pictures, start-up scripts. |
| `device/palma2/` | What differs on the Palma 2: files that take the place of the ones in `device/palma/`. |
| `apps/camera/`, `libs/booked-ui/` | The Camera app and the shared look it uses. |
| `tools/` | Builds the system image and the installer's image folder. |

The display engine and the other apps are shared by all BookedOS devices. Their source is in
[bookedos-go7](https://github.com/bookedos/bookedos-go7); [docs/BUILD.md](docs/BUILD.md) says which version this is
built from.

## Contributing

Something went wrong while installing? [Send the log](docs/INSTALL.md#send-a-log). Issues and pull requests are welcome: read [CONTRIBUTING.md](CONTRIBUTING.md). Security problems go to
[SECURITY.md](SECURITY.md), not to issues.

## Support the work

BookedOS is free and has no ads. If you want to help pay for its development, the quickest way is
[a donation on Ko-fi](https://ko-fi.com/bookedos). With a GitHub account you can also
[sponsor on GitHub](https://github.com/sponsors/bookedos).

## Licence

BookedOS is free software: you can redistribute it and modify it under the terms of the GNU Affero General Public
License, version 3 only ([LICENSE](LICENSE)). Third-party components keep their own licences: see
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). The BookedOS name and logo are trademarks: see
[TRADEMARKS.md](TRADEMARKS.md).

BookedOS is an independent project. It is not made by, endorsed by or affiliated with Onyx International (Boox),
Google, or the LineageOS project.
