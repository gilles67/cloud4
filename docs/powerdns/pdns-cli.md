# pdns-cli: manage the PowerDNS Authoritative server

`pdns-cli` manages the zones, records, TSIG keys and metadata of the PowerDNS Authoritative server through its HTTP API. It is used by hand, and by Ansible through three modules.

## Overview

```mermaid
flowchart LR
    A["Administrator (root)"] --> C["pdns-cli"]
    P["Playbook"] --> M["pdns_record<br/>pdns_zone<br/>pdns_tsigkey"]
    M -->|"--json"| C
    F["/etc/pdns-cli.toml<br/>root, 0600"] --> C
    C -->|"HTTP, X-API-Key"| S["pdns-auth"]
```

The modules contain no DNS rule: they run `pdns-cli` on the managed host.

| Element | Path on the machine | Source in `ansible/` |
| --- | --- | --- |
| Command | `/usr/local/bin/pdns-cli` | `roles/app-pdns-setup/files/pdns-cli` |
| Configuration | `/etc/pdns-cli.toml` | `roles/app-pdns-setup/templates/pdns-cli.toml.j2` |
| Tasks | - | `roles/app-pdns-setup/tasks/pdns-cli.yml` |
| Modules | - | `library/pdns_*.py` |
| Shared code of the modules | - | `module_utils/pdns_cli.py` |

It needs Python 3.11 or later and its standard library only: no Perl.

## Installation

1. Import `pdns-cli.yml` in the role, once `pdns-auth` is started.
2. Set `application.pdns.auth.ipv4` in the inventory and `pdns_auth_api_key` in a vault or a task.
3. `ansible.cfg` declares `library` and `module_utils`, so every role can use the modules.

```toml
url = "http://100.64.128.4:8081"
api_key = "..."
default_ttl = 3600   # optional
```

## Commands

Every command accepts `--json` and `--config FILE`. Commands that change something also accept `--check`, which shows the changes without doing them. Running a command twice changes nothing the second time.

### Records

```bash
pdns-cli record list server.example.h42 --type A
pdns-cli record add nas.server.example.h42 A 100.64.2.10
pdns-cli record add nas.server.example.h42 A 100.64.2.11 --append
pdns-cli record set nas.server.example.h42 A 100.64.2.12 --ttl 600
pdns-cli record delete nas.server.example.h42 A
pdns-cli record set _ldap._tcp.example.h42 SRV "0 5 389 nas.server.example.h42"
```

- Names are always full names. The final dot is optional.
- The zone is the longest existing zone that holds the name.
- `add` refuses a different existing value. `set` replaces all the values. `delete` removes all the values, or only those given.
- Supported types: A, AAAA, CAA, CNAME, MX, NS, PTR, SRV, SSHFP, TLSA, TXT.
- Write `--` before a value that starts with a dash.

**PTR.** An A or AAAA record also creates, moves and deletes its PTR record. The command stops before any change if no reverse zone exists, or if the address already points to another name. `--no-ptr` skips the PTR record. A name that starts with `*` has none.

**Names managed by Kea.** Kea DDNS adds a `DHCID` record to the names it registers. `pdns-cli` refuses to change them without `--force`. The `DHCID` record stays in place, so Kea may change the name again. This protection does not work if Kea uses `ddns-conflict-resolution-mode: no-check-without-dhcid`.

### Zones

```bash
pdns-cli zone list
pdns-cli zone show server.example.h42
pdns-cli zone create server.example.h42 --nameserver pdns-auth.app.rt0.example.h42
pdns-cli zone create 2.64.100.in-addr.arpa --nameserver pdns-auth.app.rt0.example.h42
pdns-cli zone set server.example.h42 --kind Primary
pdns-cli zone delete server.example.h42
```

The kind is `Native` by default, `Primary` for a zone copied to other servers. `delete` asks to type the name of the zone, or needs `--force`.

### TSIG keys

```bash
pdns-cli tsig create kea-ddns
pdns-cli tsig list kea-ddns --show-secret
pdns-cli tsig import kea-ddns < secret-file
pdns-cli tsig delete kea-ddns
```

`create` lets the server generate the secret. `import` reads it from standard input, in base64.

### Metadata

```bash
pdns-cli metadata list user.example.h42
pdns-cli metadata set user.example.h42 TSIG-ALLOW-DNSUPDATE kea-ddns
pdns-cli metadata delete user.example.h42 TSIG-ALLOW-DNSUPDATE
```

`set` replaces all the values.

### Exit codes

| Code | Meaning |
| --- | --- |
| 0 | Success, with or without a change |
| 1 | Error: API, configuration, missing zone |
| 2 | Wrong usage or invalid value |
| 3 | Conflict with an existing value, or name managed by Kea |

## Ansible modules

The inventory is the reference: unlike `record add`, the modules replace a different value.

```yaml
- name: Create the zones
  pdns_zone:
    name: "{{ item }}"
    nameservers: [pdns-auth.app.rt0.example.h42]
  loop: [app.rt0.example.h42, 128.64.100.in-addr.arpa]

- name: Reserve the name of the recursor
  pdns_record:
    name: pdns-recursor.app.rt0.example.h42
    value: 100.64.128.2

- name: Install the key of Kea DDNS
  pdns_tsigkey:
    name: kea-ddns
    secret: "{{ kea_ddns_secret }}"
```

| Module | Options |
| --- | --- |
| `pdns_record` | `name`, `type` (A), `value`, `ttl`, `ptr` (true), `force`, `state` |
| `pdns_zone` | `name`, `nameservers` (creation only), `kind` (Native), `force`, `state` |
| `pdns_tsigkey` | `name`, `algorithm` (hmac-sha256), `secret`, `state` |

- Full description: `ansible-doc -M library pdns_record`, from `ansible/`.
- `force: true` is required to delete a zone or to change a name managed by Kea.
- Check mode works, but a record cannot be checked before its zone exists.
- Metadata has no module: use `pdns-cli --json` and its `changed` field.

```yaml
- name: Allow Kea to update the zone
  ansible.builtin.command:
    argv: [pdns-cli, metadata, set, user.example.h42, TSIG-ALLOW-DNSUPDATE, kea-ddns, --json]
  register: result
  changed_when: (result.stdout | from_json).changed
```

## Security

- The API key gives full control of the DNS server. It is read from a file, never from an argument, because arguments are visible in the process list. A file open to other users is refused.
- HTTP redirections and proxies are ignored, so the key only goes to the configured address.
- Traffic is plain HTTP. Use it only from the host that runs `pdns-auth`.
- TSIG secrets are hidden unless `--show-secret` is given. The modules never return them.
- Names, types and addresses are checked before any call.

## Known limits

- A record and its PTR record are in two zones: the change is not atomic. If it stops halfway, running the same command again finishes it.
- Two commands running at the same time on the same name can overwrite each other.
