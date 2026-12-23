---
name: tunnelskip
description: Reach a website directly, outside the user's VPN, through the local TunnelSkip proxy (127.0.0.1:9096) while the VPN stays on. Use when a site - typically an Iranian (.ir) one such as a bank, government or shop site - times out, returns 403 or is geo-blocked because of the VPN, or when the user asks for a direct connection, e.g. "test it directly", "without the VPN", "use port 9096", «مستقیم تست کن», «بدون VPN», «از بیرون VPN», «با تانل‌اسکیپ», «با اینترنت خودم». Also use to install or set up TunnelSkip or its SwitchyOmega rule.
---

# TunnelSkip

TunnelSkip is a small Windows tray app that runs an HTTP + SOCKS5 proxy on
`127.0.0.1:9096`. Requests sent through it leave from the physical network
adapter (Wi-Fi/Ethernet) instead of the VPN, also when the VPN captures the
whole system (TUN mode). Nothing else on the system changes.

## Rules

1. **Never turn the VPN off or change its settings.** The user usually keeps it
   on because another tool needs a stable foreign IP.
2. **Going direct shows the site the user's real IP.** Use it only for the site
   in question. Never send these through it: AI services (Claude, OpenAI,
   Gemini...), or any account the user reaches only through the VPN. An IP
   change there can get the account restricted.
3. **Per command only.** Do not set `HTTP_PROXY`, `git config --global`, npm
   config or the Windows system proxy unless the user asks for exactly that.
4. Say so in your reply when a result came through the direct route.

## When to use it

- The user asks for a direct connection: use it straight away.
- An Iranian site (`.ir`, or a service that only operates in Iran) fails over
  the normal route with a timeout, connection reset, 403, 451 or a "not
  available in your region" page: retry once through TunnelSkip, then report
  both results.
- Any other site fails: ask before going direct (rule 2).
- Do not use it for a 404, 500, a login error or a bad certificate; those are
  not caused by the VPN. Never add `-k` to get past a certificate error.

## How

Check that it is running (Windows PowerShell):

```powershell
Test-NetConnection 127.0.0.1 -Port 9096 -InformationLevel Quiet
```

Compare the normal and the direct route:

```powershell
curl.exe -sS -L -m 20 -o NUL -w "normal: %{http_code}`n" https://example.ir
curl.exe -sS -L -m 20 -o NUL -w "direct: %{http_code}`n" --noproxy localhost -x http://127.0.0.1:9096 https://example.ir
```

`--noproxy localhost` matters: it overrides a `NO_PROXY` variable that could
otherwise skip the proxy silently. In Git Bash use `curl`, `-o /dev/null` and `\n`.

| Tool | One-off use |
|---|---|
| curl | `curl.exe --noproxy localhost -x http://127.0.0.1:9096 URL` |
| git | `git -c http.proxy=http://127.0.0.1:9096 clone URL` |
| pip | `pip install --proxy http://127.0.0.1:9096 PACKAGE` |
| npm | `npm install PACKAGE --proxy http://127.0.0.1:9096 --https-proxy http://127.0.0.1:9096` |
| Python requests | `requests.get(url, proxies={"http": P, "https": P})` with `P = "http://127.0.0.1:9096"` |
| Playwright | `chromium.launch({ proxy: { server: "http://127.0.0.1:9096" } })` |
| From a Docker container | not reachable: TunnelSkip listens on the host's loopback only |

Built-in web fetch/search tools usually cannot use a local proxy. Use curl or
Playwright instead.

## If port 9096 is closed

1. The user may have picked another port. Read it, then use that one:
   `(Get-Content "$env:APPDATA\TunnelSkip\config.json" | ConvertFrom-Json).port`
2. The app may be installed but not running. Ask the user to open TunnelSkip.
3. If it is not installed, tell the user and offer to install it:
   https://github.com/sajabootorabi-bit/tunnelskip/releases/latest
   (`TunnelSkip.exe`, Windows only, no installer, not code-signed). Download and
   run it only after the user agrees, and compare its SHA-256 with
   `SHA256SUMS.txt` from the same release first.

## If the direct route fails too

- **502 or a timeout for every site:** the VPN's kill switch may be blocking all
  traffic outside the tunnel.
- **`fake IPs` in `%APPDATA%\TunnelSkip\tunnelskip.log`:** the VPN app answers DNS
  with placeholder addresses and blocks direct DNS. The user has to turn off
  FakeIP or strict route in that app.
- **Only this site fails:** it is probably down, or blocked on the user's own
  connection. TunnelSkip does not bypass filtering.

## Browser: SwitchyOmega

To have Iranian sites go direct automatically in Chrome, guide the user through
this; the settings live in their browser:

1. Install Proxy SwitchyOmega 3 (ZeroOmega):
   https://chromewebstore.google.com/detail/pfnededegaaopdmhkdmcofjmoldfiped
2. New profile > Proxy Profile, name `TunnelSkip`: protocol HTTP, server
   `127.0.0.1`, port `9096`. Apply changes.
3. In the `auto switch` profile add a Host wildcard rule `*.ir` > `TunnelSkip`.
   Default: `[Direct]` for a TUN-mode VPN. If the VPN app only offers a local
   proxy port, make a second proxy profile for that port and use it as default.
4. Pick `auto switch` from the extension's toolbar icon. Iranian sites without
   `.ir` (for example digikala.com) need their own rule.
