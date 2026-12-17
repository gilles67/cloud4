# app-technitium-setup

Deploys [Technitium DNS Server](https://technitium.com/dns/) in a rootful
Podman pod declared as quadlets, then configures it through its HTTP API
with the `effectivelywild.technitium_dns` collection: DNS settings, zones and
one DHCP scope per relayed bridge.

## Requirements

- `asset-podman-setup` runs first (see `playbooks/technitium-setup.yml`): it
  creates the bridge (`br-pod-<app>`) and the Podman network. This role then
  calls its `tasks/pod.yml` to create and start the pod.
- The `effectivelywild.technitium_dns` collection, from `ansible/`:

  ```bash
  ansible-galaxy collection install -r requirements.yml
  ```

## What the role does

| Step | Result on the host |
| --- | --- |
| Podman | Secret `technitium-admin-password`, image pulled, quadlets `technitium.container` and `technitium-config.volume`; `technitium.pod` and `technitium-pod.service` come from `asset-podman-setup` |
| Firewall (ufw) | Routed DNS (53 tcp/udp) from the client networks, routed web console from `web_console.allowed`, pod outbound through each WAN, DHCP replies from the pod to the relay agent (udp 67 in on the pod bridge) |
| API | Login from the router to `http://<pod ip>:5380`, settings, missing zones, DHCP scopes created, updated and enabled |

## Container security

- `UserNS=auto` on the pod: the container root is an unprivileged host range.
- `DropCapability=ALL`, no added capability: ports 53 and 67 are bound
  thanks to the pod sysctl `net.ipv4.ip_unprivileged_port_start=53`.
- `NoNewPrivileges=true`, read-only root file system (`container.read_only`).
- Dedicated address (`.2` of the pod network), no host network, no published
  port: access goes through the router and ufw.
- The config volume is mounted with `:U` so its ownership follows the
  user namespace range, which `UserNS=auto` may change at each start.

## Variables

All variables live under `application.technitium` in the inventory. Defaults
are in `defaults/main.yml` (`technitium_defaults`) and merged recursively.

| Key | Default | Description |
| --- | --- | --- |
| `podman.network.{name,br,ipv4}` | required | Same keys as `asset-podman-setup` |
| `admin_password` | required | Admin password, from Ansible Vault (12+ characters) |
| `admin_user` | `admin` | API login |
| `image` / `version` | `docker.io/technitium/dns-server` / `15.6.2` | Pinned image |
| `domain` | `dns.<inventory_hostname>` | `dnsServerDomain` |
| `container.read_only` | `true` | Read-only root file system |
| `container.capabilities` | `[]` | Capabilities added after `ALL` is dropped |
| `web_console.http_port` | `5380` | Web console and API port |
| `web_console.allowed` | `[]` | Networks allowed to reach the console through the router |
| `dns.clients` | relayed bridges | Networks allowed to query (ufw and recursion ACL) |
| `dns.settings` | `{}` | Server settings, keys listed in `vars/main.yml` |
| `dns.zones` | `[]` | Zones created when missing (`name`, `type`, `forwarder`, `protocol`, ...) |
| `dhcp.enabled` | `true` | Manage the DHCP scopes |
| `dhcp.defaults` | `pool_offset: 10`, `lease_time: 1d` | Default scope options |
| `dhcp.scopes.<bridge>` | `{}` | Per bridge overrides, same keys as below plus `name` |

### Server settings

`dns.settings` takes the parameter names of the Technitium API, for example:

```yaml
dns:
  settings:
    forwarders: [1.1.1.1, 9.9.9.9]
    forwarderProtocol: Udp
    enableBlocking: true
    blockListUrls:
      - https://raw.githubusercontent.com/StevenBlack/hosts/master/hosts
```

Only the keys listed in `vars/main.yml` are accepted: any other key stops the
run. To support a new one, add it to that list and to the "DNS settings" task
of `tasks/api.yml`. An empty list clears `forwarders`, `blockListUrls` or
`recursionNetworkACL`.

### DHCP scopes

A scope is created for every `system.network.iface.<bridge>` whose
`dhcp_server.relay` is the pod address. Its options use the same keys as the
systemd-networkd DHCP server of the guest network:

```yaml
br-user0:
  ip:
    - address: 10.3.1.254/24
  dhcp_server:
    relay: 10.3.128.2
    pool_offset: 10          # first address: .10
    pool_size: 200           # default: up to 10 addresses before broadcast
    lease_time: 12h          # Nd, Nh, Nm, combined (1d12h) or seconds
    dns: [10.3.128.2]        # default: the pod address
    domain: user.home        # also enables dynamic DNS updates and creates the zone
    reservations:
      - { host: printer, mac: "aa:bb:cc:dd:ee:ff", ip: 10.3.1.5 }
```

The router address (`.254`) is the gateway and is excluded from the pool if
it falls inside. The relay agent address (giaddr) selects the scope, so the
scope name is free (default: the bridge name).

## Idempotence

The collection modules read the server state and only send what differs, so
a second run reports no change; check mode is supported. Zones are only
created, never modified. Scopes or zones removed from the inventory are left
in place.

## Limits

- `admin_password` initialises the server only when the config volume is
  empty. To change it, change it in the web console first, then in the vault.
- The collection logs in with the password in the query string of a request
  from the router to the pod (never leaves the host); the session expires
  after 30 minutes.
- IPv6 (`/112`) is not handled yet.
