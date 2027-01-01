# pdns-cli: manage the PowerDNS Authoritative server

`pdns-cli` manages the zones, records, TSIG keys and metadata of the PowerDNS Authoritative server through its HTTP API. It is used by hand, and by Ansible through the collection `h42.powerdns_auth`.

## Overview

```mermaid
flowchart LR
    A["Administrator"] -->|"options or variables"| C["pdns-cli"]
    P["Playbook"] --> M["h42.powerdns_auth<br/>pdns_zone, pdns_record<br/>pdns_tsigkey, pdns_metadata"]
    M -->|"variables, --json"| C
    C -->|"HTTP, X-API-Key"| S["pdns-auth"]
```

The modules contain no DNS rule: they run `pdns-cli` on the managed host.

| Element | Path on the machine | Source in `ansible/` |
| --- | --- | --- |
| Command | `/usr/local/bin/pdns-cli` | `roles/app-pdns-setup/files/pdns-cli` |
| Tasks | - | `roles/app-pdns-setup/tasks/pdns-cli.yml` |
| Collection | - | `collections/ansible_collections/h42/powerdns_auth/` |

It needs Python 3.11 or later and its standard library only: no Perl.

## Installation

1. Import `pdns-cli.yml` in the role `app-pdns-setup`.
2. `ansible.cfg` declares `./collections` in `collections_path`, so every role can use the collection.

## Connection

The URL and the key of the API are required. There is no configuration file and no default value.

| Setting | Option | Variable |
| --- | --- | --- |
| URL | `--url` | `PDNS_CLI_URL` |
| Key | `--api-key` | `PDNS_CLI_API_KEY` |

The option wins over the variable. If a value is missing, the command stops with code 2:

```text
pdns-cli: no API key: use --api-key or PDNS_CLI_API_KEY
```

Prefer the variable for the key: an option is visible in the process list and in the shell history. To enter the key without showing it:

```bash
export PDNS_CLI_URL=http://100.64.128.4:8081
read -rs PDNS_CLI_API_KEY && export PDNS_CLI_API_KEY
```

`sudo` usually removes these variables: set them in the root session.

## Commands

The options go after the action: `pdns-cli zone list --json`. Every command accepts `--url`, `--api-key` and `--json`. Commands that change something also accept `--check`, which shows the changes without doing them. Running a command twice changes nothing the second time.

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
- A new record has a TTL of 3600 seconds, unless `--ttl` is given.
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
| 1 | Error: API, missing zone |
| 2 | Wrong usage, invalid value, missing URL or key |
| 3 | Conflict with an existing value, or name managed by Kea |

## Ansible collection

The modules are in the collection `h42.powerdns_auth`. An Ansible collection name cannot contain a dash.

The inventory is the reference: unlike `record add`, the modules replace a different value. `url` and `api_key` are required; the group `api` sets them once for all the modules:

```yaml
- hosts: all
  module_defaults:
    group/h42.powerdns_auth.api:
      url: http://100.64.128.4:8081
      api_key: "{{ pdns_api_key }}"
  tasks:
    - name: Create the zones
      h42.powerdns_auth.pdns_zone:
        name: "{{ item }}"
        nameservers: [pdns-auth.app.rt0.example.h42]
      loop: [user.example.h42, app.rt0.example.h42, 128.64.100.in-addr.arpa]

    - name: Reserve the name of the recursor
      h42.powerdns_auth.pdns_record:
        name: pdns-recursor.app.rt0.example.h42
        value: 100.64.128.2

    - name: Install the key of Kea DDNS
      h42.powerdns_auth.pdns_tsigkey:
        name: kea-ddns
        secret: "{{ kea_ddns_secret }}"

    - name: Allow Kea to update the zone
      h42.powerdns_auth.pdns_metadata:
        zone: user.example.h42
        kind: TSIG-ALLOW-DNSUPDATE
        value: [kea-ddns]
```

| Module | Options, besides `url` and `api_key` |
| --- | --- |
| `pdns_zone` | `name`, `nameservers` (creation only), `kind` (Native), `force`, `state` |
| `pdns_record` | `name`, `type` (A), `value`, `ttl`, `ptr` (true), `force`, `state` |
| `pdns_tsigkey` | `name`, `algorithm` (hmac-sha256), `secret`, `state` |
| `pdns_metadata` | `zone`, `kind`, `value`, `state` |

- Full description: `ansible-doc h42.powerdns_auth.pdns_record`, from `ansible/`.
- `force: true` is required to delete a zone or to change a name managed by Kea.
- Check mode works, but a record or a metadata cannot be checked before its zone exists.

## Security

- The API key gives full control of the DNS server. Keep it in Ansible Vault, or in a file readable by root only.
- With `--api-key`, the key is visible to every user of the host while the command runs. The modules use the variable, and hide the key in the Ansible logs.
- `pdns-cli` never shows the key and never writes it to a file.
- HTTP redirections and proxies are ignored, so the key only goes to the configured address.
- Traffic is plain HTTP. Use it only from the host that runs `pdns-auth`.
- TSIG secrets are hidden unless `--show-secret` is given. The modules never return them.
- Names, types and addresses are checked before any call.

## Known limits

- A record and its PTR record are in two zones: the change is not atomic. If it stops halfway, running the same command again finishes it.
- Two commands running at the same time on the same name can overwrite each other.
