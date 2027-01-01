# fetch-rpz: block lists for the PowerDNS Recursor

`fetch-rpz` downloads a block list, checks it, and replaces the file used by the PowerDNS Recursor. A systemd timer runs it every night.

The lists are in RPZ format (Response Policy Zone): a DNS zone file where each record names a domain to block.

## Overview

```mermaid
flowchart TD
    T["fetch-rpz.timer<br/>every night"] --> S["fetch-rpz.service"]
    S --> D["Download over HTTPS"]
    D --> C{"List valid?"}
    C -->|yes| R["Replace the file"]
    R --> N{"Another list?"}
    N -->|yes| D
    N -->|no| L["Reload the Recursor,<br/>if it is running"]
    C -->|no| F["Keep the current file<br/>Stop, service failed"]
```

| Element | Path on the machine | Source in `app-pdns-setup` |
| --- | --- | --- |
| Script | `/usr/local/bin/fetch-rpz` | `files/fetch-rpz` |
| Service | `/etc/systemd/system/fetch-rpz.service` | `templates/fetch-rpz.service.j2` |
| Timer | `/etc/systemd/system/fetch-rpz.timer` | `files/fetch-rpz.timer` |
| Lists | `/opt/cloud4/pdns/recursor/config/rpz/<name>.rpz` | Downloaded |

The lists are downloaded by the host, never by the Recursor. The container reads them through a read-only volume, as `/etc/powerdns/rpz/<name>.rpz`.

## The script

```bash
fetch-rpz DESTINATION URL
```

It needs Python 3 and its standard library only: no `curl`, `wget` or Perl.

### Checks

| Check | Limit | Reason |
| --- | --- | --- |
| Address | `https://` only, redirections included | The list cannot be changed on the way |
| Size | 100 MB at most | Protects the memory of the host |
| Header | A `SOA` record is present | Refuses a web page or an error message |
| Records | Only `<domain> CNAME .` | A list can block a domain, never redirect it |
| Number of entries | 100,000 at least | Refuses an empty or truncated list |

The limits are constants at the top of the script: `MIN_ENTRIES`, `MAX_BYTES` and `TIMEOUT`.

### Replacement

The new list is written to a temporary file in the same folder, then renamed. The Recursor sees either the old list or the new one, never a partial file.

If a check fails, the current file is kept and the script ends with code 1:

```text
fetch-rpz: /opt/cloud4/pdns/recursor/config/rpz/ads.rpz not updated: HTTP Error 404: Not Found
```

## Integration with systemd

**Timer.** It starts the service every day between 04:30 and 05:00. The random delay avoids calling the source at a fixed time. If the machine was off, the update runs at the next boot.

**Service.** It runs one `fetch-rpz` command per list, then reloads the Recursor with `rec_control reload-yaml`. The reload is skipped when the Recursor is stopped, as during the first installation.

If a list is refused, the service stops there and stays in the `failed` state. The following lists are not updated and the Recursor is not reloaded: it keeps working with the lists already in memory.

The service runs as root, because `podman exec` needs it.

## Integration with Ansible

### Inventory

```yaml
application:
  pdns:
    recursor:
      rpzs:
        - name: malware
          url: https://raw.githubusercontent.com/hagezi/dns-blocklists/main/rpz/tif.medium.txt
        - name: ads
          url: https://raw.githubusercontent.com/hagezi/dns-blocklists/main/rpz/multi.txt
          apply: [10.3.1.0/24, 10.3.4.0/24]
```

| Key | Role |
| --- | --- |
| `name` | File name and policy name in the logs. Lowercase letters, digits and `_` only: it is also used as a Lua variable name |
| `url` | HTTPS address of the list |
| `apply` | Networks where the list is active. Without it, the list applies to every client |

`fetch-rpz` uses `name` and `url`. `apply` is handled by the Lua script of the Recursor (`filters.lua`).

### Tasks

`tasks/pdns-recursor.yml` includes `tasks/fetch-rpz.yml`:

```yaml
- name: Install the block list updater
  ansible.builtin.include_tasks:
    file: fetch-rpz.yml
  when:
    - application.pdns.recursor.rpzs is defined
```

The order matters:

1. Create the `rpz` folder.
2. Include `fetch-rpz.yml`, which installs the script and the units, then downloads the missing lists.
3. Start the Recursor. It needs every list declared in `recursor.yml`.

Ansible downloads a list only when its file is missing. Later updates are left to the timer.

## Operation

| Need | Command |
| --- | --- |
| Update now | `systemctl start fetch-rpz.service` |
| Result of the last update | `systemctl status fetch-rpz.service` |
| History | `journalctl -u fetch-rpz.service` |
| Next update | `systemctl list-timers fetch-rpz.timer` |
| Lists loaded by the Recursor | `journalctl -u pdns-recursor \| grep "Done loading RPZ"` |
| Blocked requests | `journalctl -u pdns-recursor \| grep rpz-block` |

### Add a list

1. Add an entry to `rpzs` in the inventory.
2. Run the `pdns-setup.yml` playbook: the new list is downloaded.
3. Restart the Recursor: `systemctl restart pdns-recursor`.

The list must be in RPZ format and have at least 100,000 entries. For a smaller list, lower `MIN_ENTRIES`.

### Change the address of a list

Run the playbook, then `systemctl start fetch-rpz.service`. Otherwise the new address is used the following night.

### Remove a list

Remove the entry from the inventory, run the playbook and restart the Recursor. The `.rpz` file stays on the machine and can be deleted by hand.

## Troubleshooting

| Message | Meaning | Action |
| --- | --- | --- |
| `HTTP Error 404` | The list was moved or renamed | Check the address on the site of the list |
| `urlopen error` | No network, DNS or TLS failure | Check the Internet connection and name resolution |
| `unexpected record at line N` | Wrong format, or a record that does more than block | Check that the address points to the RPZ version |
| `only N entries` | List empty, truncated or too small | Try again later, or lower `MIN_ENTRIES` |
| `no SOA record` | The file is not an RPZ zone | Check the address |
| Service failed after the downloads | The Recursor refused the reload | `journalctl -u pdns-recursor` |

## Limits

- HTTPS proves where the list comes from, not that its content is right. A domain blocked by mistake at the source is blocked here too.
- Do not use `fetch-rpz` for a list of exceptions: it refuses `rpz-passthru.` records.
- A failed update sends no alert. Check with `systemctl --failed`.
