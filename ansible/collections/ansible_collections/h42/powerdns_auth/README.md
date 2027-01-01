# h42.powerdns_auth

Ansible collection that manages a PowerDNS Authoritative server.

| Module | Use |
| --- | --- |
| `pdns_zone` | Zones |
| `pdns_record` | Records, with automatic PTR records |
| `pdns_tsigkey` | TSIG keys |
| `pdns_metadata` | Zone metadata |

The modules run `pdns-cli` on the managed host. Install it first with the role `app-pdns-setup`.

```yaml
- hosts: all
  module_defaults:
    group/h42.powerdns_auth.api:
      url: http://100.64.128.4:8081
      api_key: "{{ pdns_api_key }}"
  tasks:
    - name: Reserve the name of the recursor
      h42.powerdns_auth.pdns_record:
        name: pdns-recursor.app.rt0.example.h42
        value: 100.64.128.2
```

Full documentation: `docs/powerdns/pdns-cli.md` in the `cloud4` repository, or `ansible-doc h42.powerdns_auth.pdns_record`.
