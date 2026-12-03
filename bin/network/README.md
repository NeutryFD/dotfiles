# network

| Script | What it does |
|---|---|
| `vpn.sh` (alias `vpn`) | Runs one VPN per client and sshuttle tunnels over it, see below |
| `dns.sh` | Points `/etc/resolv.conf` at the home DNS server, or at `127.0.0.1` when it is unreachable |

# vpn

Client configs live in `~/.config/vpn/` (format: [`config/vpn/`](../../config/vpn/README.md)).

## Commands

| Command | Effect |
|---|---|
| `vpn` | fzf picker over clients and `client/tunnel` entries, then `up`. The preview shows the gateway, state, SSH target, route, subnets and the exact command |
| `vpn up <client>` | `sudo openfortivpn -c …` / `sudo openvpn --cd … --config …` in the foreground, Ctrl-C stops it. wireguard: `sudo wg-quick up <config>`, then `vpn` holds the foreground until Ctrl-C or the interface disappears, and runs `sudo wg-quick down <config>` on exit |
| `vpn up <client>/<tunnel>` | If the remote already routes through a VPN: sshuttle in the foreground. Otherwise: the VPN in the foreground, then sshuttle in the background once the remote routes through `ppp*`/`tun*`/`wg*` (log in `$XDG_RUNTIME_DIR/vpn/<client>-<tunnel>.log`). The tunnel stops when the VPN exits |
| `vpn down [<client>[/<tunnel>]]` | Stop a tunnel, a client (tunnels first) or everything |
| `vpn status [--json]` | VPNs, tunnels, unmanaged sshuttle/VPN processes, VPN interfaces |
| `vpn list` / `vpn edit <target>` | List entries / open the client dir or a tunnel file in `$EDITOR` |

A tunnel with `via="a b"` nests over another tunnel. `vpn up` on it, in order:
1. one of its via tunnels is already up: it runs in the foreground, its ssh going through that tunnel;
2. its remote answers directly (1 s TCP probe of the `ssh -G` hostname and port, ignoring `ProxyJump`): it runs as a normal tunnel;
3. otherwise the first via tunnel whose remote answers (or its first `ProxyJump` host) runs in the foreground, and once the remote answers through it the tunnel starts in the background like after a VPN (log `<client>-<tunnel>.log`, `sudo -n -v`, BatchMode). Ctrl-C, closing the terminal or the outer tunnel dropping stops both.

When nothing answers it fails listing what it tried. `vpn down` on the outer tunnel stops the nested one first.

`VPN_TIMEOUT` (default 90 s) bounds the wait between the VPN process starting (after the sudo prompt) and the tunnel remote routing through it, and between the outer sshuttle starting ssh and the nested remote answering through it (so it includes a 2FA prompt).

## Privileges and the terminal

The VPN lives as long as its terminal: Ctrl-C, closing the terminal or the VPN dropping stops its tunnels first, then the VPN. sudo runs the VPN in a session of its own, so `vpn` starts it as a background job and signals it itself on exit (no password needed for that).

wg-quick leaves no process behind, so the wireguard interface is removed with `sudo -n wg-quick down` using the ticket cached by `up`. If the ticket has expired, Ctrl-C asks for the password. After TERM or a closed terminal, `vpn` prints the exact command to run, and `vpn down <client>` also works because it removes a leftover interface itself.


`sudo` asks for the password every time. sshuttle runs as the user and calls `sudo` itself for its firewall rules. In the background case, the sudo ticket cached for this terminal by `sudo openfortivpn` is refreshed with `sudo -n -v` right before sshuttle starts. If the ticket has expired, the tunnel is not started and you are told to run it from another terminal. Background sshuttle uses `ssh -o BatchMode=yes` (unless `args` sets `-e`), so neither sudo nor ssh can prompt over the VPN's password/OTP prompt.

## status --json (version 1)

The key set is fixed. Keys are always present and `null` when unknown. Times are Unix epoch seconds.

```
{
  "version": 1,
  "generated": <epoch>,
  "clients": [{
    "name": "leonardo", "label": "Leonardo", "color": "#rrggbb" | null,
    "error": null | "<config error>",
    "vpn": null | {
      "type": "openfortivpn" | "openvpn" | "wireguard",
      "state": "up" | "connecting" | "down",
      "up": <bool>, "managed": <bool>,          managed = started by vpn.sh
      "pid": <int> | null, "iface": "ppp0" | null, "since": <epoch> | null,
      "config": "<absolute path>"
    },
    "tunnels": [{
      "name": "internal", "id": "leonardo/internal", "error": null | "<config error>",
      "state": "up" | "down", "up": <bool>, "managed": <bool>,
      "pid": <int> | null, "since": <epoch> | null,
      "remote": "<ssh alias>", "subnets": [..], "exclude": [..],
      "dns": <bool>, "auto_nets": <bool>, "needs_vpn": <bool>,
      "route": null | {"ip": "<ipv4>" | null, "dev": "ppp0" | null, "via_vpn": <bool>},
      "log": "<path>" | null,
      "via": [..],                              tunnels it can nest over
      "nested_in": "external" | null            the tunnel it runs over now
    }]
  }],
  "unmanaged": {
    "vpns":    [{"pid": <int>, "type": "openvpn", "config": "<path>" | null, "since": <epoch>}],
    "tunnels": [{"pid": <int>, "remote": "<alias>" | null, "subnets": [..], "client": "<client with that remote>" | null, "since": <epoch>}]
  },
  "interfaces": [{"name": "ppp0", "up": <bool>, "addr": "<ipv4>" | null}]
}
```

An openfortivpn/openvpn process started outside `vpn` counts as that client's VPN (`managed: false`) when its config path matches. A wireguard VPN is `up` while its interface is up. It is `managed` while the `vpn up` that started it is still running (`pid` is that process), and otherwise external with `pid: null`. An external sshuttle counts as a tunnel when its remote and subnet set match. Anything else is listed under `unmanaged`.
