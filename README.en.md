<div align="center">
  <img src="assets/logo.svg" width="96" alt="TunnelSkip">
  <h1>TunnelSkip</h1>
  <p><b>A split-tunnel tool for developers on Windows</b></p>
  <p><a href="../../releases/latest">Download</a> · <a href="README.md">فارسی</a> · by <a href="https://onedegree.ir">OneDegree</a></p>
</div>

Many people in Iran have to keep a VPN on all day because their tools are sensitive to IP changes, while banks, government portals and many other Iranian sites refuse VPN connections. The usual workaround is turning the VPN off and on again.

TunnelSkip leaves the VPN on. It runs a small local proxy (SOCKS5 and HTTP on `127.0.0.1:9096`), and whatever you send through it leaves from your physical network adapter, even when the VPN captures the whole system in TUN mode.

It takes traffic **out** of a VPN tunnel. It is not a censorship-circumvention tool.

## Features

- Finds your Wi-Fi/Ethernet adapter automatically, or lets you pick one
- Follows IP changes when you switch networks
- Tray icon with a quick panel, plus a local dashboard with ready-made commands for Chrome, VS Code, Git, npm, pip and the terminal
- Listens on `127.0.0.1` only and sends no telemetry

The interface is currently in Persian.

## Use

1. Download `TunnelSkip.exe` from [Releases](../../releases/latest) and run it. No installation needed.
2. Click the tray icon to open the panel.
3. Set an app's SOCKS5 or HTTP proxy to `127.0.0.1:9096`.

The exe is not code-signed, so Windows SmartScreen may warn you (More info → Run anyway). Every release lists its SHA-256, and you can build it yourself.

### Chrome: Iranian sites direct, everything else over the VPN

1. Install [Proxy SwitchyOmega 3 (ZeroOmega)](https://chromewebstore.google.com/detail/pfnededegaaopdmhkdmcofjmoldfiped).
2. Create a proxy profile named `TunnelSkip`: HTTP, `127.0.0.1`, port `9096`.
3. In **auto switch**, add a Host wildcard rule `*.ir` → `TunnelSkip`. Set the default to `[Direct]` for a TUN-mode VPN, or to a second proxy profile if your VPN only provides a proxy port.
4. Apply, then select **auto switch** from the extension icon.

### Claude Code and Codex

The repo ships an [agent skill](skills/tunnelskip/SKILL.md). Paste this to your agent:

```text
Install the skill from https://github.com/sajabootorabi-bit/tunnelskip (skills/tunnelskip/SKILL.md) for my user account, then test it with a .ir site.
```

Or copy `SKILL.md` to `~/.claude/skills/tunnelskip/` (Claude Code) or `~/.agents/skills/tunnelskip/` (Codex).

## Limits

- Windows only.
- TCP and IPv4 only; no UDP.
- Hostnames are resolved by the system, so DNS lookups may still go through the VPN.
- If the VPN returns fake IPs, TunnelSkip asks your adapter's own DNS servers. If the VPN blocks those too, turn off FakeIP or strict route in the VPN app.
- A VPN kill switch blocks the direct route as well.
- Sites you open directly see your real IP. Keep IP-sensitive services on the VPN.

## Run or build from source

```bash
pip install -r requirements.txt
python run.py --tray
build_scripts\build.bat   # creates dist\TunnelSkip.exe
```

## License

[MIT](LICENSE) © 2026 OneDegree. Bundles the [Vazirmatn](https://github.com/rastikerdar/vazirmatn) font under the [OFL 1.1](assets/fonts/OFL.txt).
