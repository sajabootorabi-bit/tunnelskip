<div align="center">
  <img src="assets/logo.svg" width="96" alt="TunnelSkip">
  <h1>TunnelSkip</h1>
  <p><b>A split-tunnel tool for developers on Windows</b></p>
  <p><a href="../../releases/latest">Download</a> · <a href="README.md">فارسی</a> · by <a href="https://onedegree.ir">OneDegree</a></p>
</div>

Your VPN is on, but some apps should connect directly. TunnelSkip runs a small local proxy (SOCKS5 and HTTP on `127.0.0.1:9096`). Traffic from any app you point at it leaves through your physical network adapter instead of the VPN. Everything else on the system stays as it is.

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

## Limits

- Windows only.
- TCP and IPv4 only; no UDP.
- Hostnames are resolved by the system, so DNS lookups may still go through the VPN.

## Run or build from source

```bash
pip install -r requirements.txt
python run.py --tray
build_scripts\build.bat   # creates dist\TunnelSkip.exe
```

## License

[MIT](LICENSE) © 2026 OneDegree. Bundles the [Vazirmatn](https://github.com/rastikerdar/vazirmatn) font under the [OFL 1.1](assets/fonts/OFL.txt).
