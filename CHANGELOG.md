# Changelog

Notable changes to the lists, tools and guides. The lists' contents also refresh every day from their sources; those
automatic updates aren't listed here. Dates are UTC.

## 2026-12-17

### Fixed
- **App server search:** `messaging` and `video-streaming` never got their turn, and `live-streaming` only sometimes, because
  the weekly search ran out of time. Each app domain is now checked about once a week, in short daily runs, and names found
  before are kept.

## 2026-12-16

### Added
- **One-link lists:** `starter` (everyone), `family` (kid-safe) and `mini` (single computers and slow devices).
- **`dns-bypass`:** only encrypted-DNS servers, so VPNs keep working (unlike `vpn-proxy-bypass`).
- **Version number** in the header of every list that has one, e.g. `2026.12.16.0317`. It changes only when the contents
  change. (`unifi/` files can't hold comments, so they have none.)
- **Tests** for the build script, and an issue that opens by itself when the daily build has failing sources.

### Changed
- **Installers** first ask a simple 1-2-3-4 question (1-2 on Windows); the full menu is the last choice. Pressing Enter picks
  `starter` on macOS and Linux, and `mini` on Windows, Android and EdgeRouter.
- **One dead source no longer freezes a list:** it's rebuilt from the others if it loses less than 10%. Downloads are retried.
- **README:** a shorter Quick start.

### Fixed
- **`security` stopped updating on 2026-10-21**, when abuse.ch began requiring a key for URLhaus and ThreatFox downloads.
  URLhaus now comes from the malware-filter mirror; ThreatFox is off for now, as it needs a key and
  abuse.ch's permission.
- **Normal sites blocked by mistake:** Gravatar, Netflix video servers, Pocket, Pastebin, amazon.ie, name.com, AWS Amplify
  and others are now protected.
- **Installers cancelled their own recommended choice** (over the size limit), including with `--yes`.
- Changes to `protected.txt` now start a build.

## 2026-10-10

### Added
- **Lists:** `ads-regional` (36 regional sources: Arabic, Chinese, Cyrillic, Turkish, Persian, Hebrew, Japanese, Korean,
  Vietnamese, Indonesian, European), `game-consoles`, `gaming-platforms`, `youtube`, `video-streaming`, `messaging`,
  `chat-strangers`, `cheating`, `remote-control`, `crypto-trading`, `security-strict`, `file-sharing`,
  `windows-telemetry`, `shopping`, `fake-news`, `cults`, `url-shorteners`.
- **AdGuard sources:** AdGuard Home's default filter catalogue, its *Blocked services* rules (for `youtube`,
  `social-media`, `messaging`, `video-streaming`, `gaming-platforms`, `ai-chatbots` and others) and the DNS-compatible
  sections of AdguardFilters, including regional ones.
- **Device installers** in `install/`: `macos.sh`, `linux.sh`, `windows.ps1`, `android.sh` (Termux) and
  `edgerouter.sh`. They show a menu of all lists, back up the hosts file, update daily, and can remove everything. They're
  tested automatically on Windows, macOS and Linux.
- **Browser lists** `browser/youtube-ads-ublock.txt` and `browser/youtube-ads-adguard.txt`, built daily from uBlock
  Origin's and AdGuard's YouTube rules.
- **Router and NAS formats:** `unifi/` files for UniFi's content filter, and MikroTik (`.rsc`) and EdgeRouter versions
  of the IP list.
- **Docker files** `docker/adguardhome/compose.yaml` and `docker/pihole/compose.yaml`, tested automatically.
- **Guides:**
  - **Routers:** UniFi, pfSense, OPNsense, OpenWrt, MikroTik, EdgeRouter, GL.iNet, Asus, mesh Wi-Fi, Starlink / 4G / 5G,
    Omada and other routers.
  - **NAS and servers:** Synology, QNAP, TrueNAS, Unraid, OpenMediaVault, Proxmox VE, Raspberry Pi, Docker, Home
    Assistant, AdGuard Home on Windows / Mac, and Technitium.
  - **Devices:** iPhone / iPad, Chromebook, smart TVs, game consoles, and away from home (Tailscale, encrypted DNS).
- **README:** Quick start, Choose your setup, What each list blocks, Is it working?, Troubleshooting FAQ, and an
  automatically generated table of contents.
- **Safety guard:** `protected.txt` lists essential sites (Google, Microsoft, Apple, WhatsApp, PayPal, big CDNs...). Every
  build removes them from any list not meant to block them.

- **Contributing:** `CONTRIBUTING.md`, five issue forms (blocked by mistake, should be blocked, list or source
  request, guide problem, script bug) and a pull request checklist.
- **Security policy and Code of Conduct:** `SECURITY.md` (how to report problems privately, scope, built-in
  safeguards) and the Contributor Covenant 2.1, with reports handled through GitHub.
- **License:** GPL-3.0 for the repository. The generated lists also stay under their sources' licenses, a few of which
  are non-commercial.

### Changed
- **Guides moved out of the README** into separate pages in `docs/` (lists, devices, routers, servers & NAS, TVs &
  consoles, troubleshooting, maintainers). The README is now a short front page with a Guides index. Every page has its
  own contents list and "Back to top" links, and the build checks that every link between pages works.
- **IP lists:** neighbouring ranges are merged (226 → about 70 IPv4 entries; same coverage).
- **List containment is now guaranteed:** `ads-and-tracking-extended` always includes all of `ads-and-tracking`, and
  `smart-tv` all of `game-consoles`.
- **`youtube-ads`** now uses AdGuard's Google/YouTube ad rules and keeps AdGuard's exceptions, so Google's sponsored search
  links work again.

### Fixed
- **`ads-and-tracking` and `ads-and-tracking-extended` blocked `t.co`,** breaking every link on X/Twitter.
- **`phishing-and-scams` blocked `bit.ly`,** breaking bit.ly links.
- **`chat-strangers`** no longer blocks WhatsApp, Teams, Skype, imo or Discord.
- **Adblock rules written as `|domain^`, `||domain^|` or `||domain`** were skipped, losing AdGuard's exceptions and some
  rules (including Nintendo telemetry).
- **The README wrongly said `security` contains `phishing-and-scams`;** it covers only about a third of it.
- **Windows installer:** `-Update` read the saved lists as "True".
- **Docker Pi-hole:** updating reset the password; it's now kept in a `.env` file.

## 2026-10-09

### Added
- **Lists:** `youtube-ads`, `gambling`, `adult`, `social-media`, `crypto-mining`, `phishing-and-scams`, `live-streaming`
  (Bigo, Likee, MICO, Chamet and ~45 more apps) with Bigo's IP ranges, `dating`, `vpn-proxy-bypass`, `piracy`, `drugs`,
  `online-games`, `violence-hate`, `ai-chatbots`, `safesearch-bypass`, `stalkerware`.
- **More malware feeds** in `security` (abuse.ch ThreatFox, Dandelion Sprout's Anti-Malware).
- **Weekly discovery of app server names** from public certificate logs (`apps/*.json`), and README tables generated
  automatically.

### Changed
- **WhatsApp** stays working in `social-media`, including its media servers.

## 2026-10-08

### Changed
- **Lists rebuilt from maintained sources.** The old upstream, Developer Dan's (lightswitch05) lists, was archived in
  2024. The lists are now rebuilt every day from HaGeZi, OISD, StevenBlack, AdAway, AdGuard, EasyList and others.
- **Three formats per list:** adblock (AdGuard Home / Pi-hole v6), plain domains and hosts.
- **The original four list addresses keep working.**
- **New lists:** `smart-tv` and `security`.

## 2019-06-04

- **First release:** `ads-and-tracking`, `ads-and-tracking-extended`, `mobile-ads`, `mobile-spyware`.
