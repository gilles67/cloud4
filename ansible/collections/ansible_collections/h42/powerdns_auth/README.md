# h42.powerdns_auth

Ansible collection that manages a PowerDNS Authoritative server.

| Module | Use |
| --- | --- |
| `pdns_zone` | Zones |
| `pdns_record` | Records, with automatic PTR records |
| `pdns_tsigkey` | TSIG keys |
| `pdns_metadata` | Zone metadata |

| Filter | Use |
| --- | --- |
| `reverse_zone` | Name of the reverse zone of an IPv4 or IPv6 network |

`reverse_zone` runs on the control node and needs no library. The prefix length must be a multiple of 8 in IPv4, of 4 in IPv6:

```yaml
"{{ '10.3.1.0/24' | h42.powerdns_auth.reverse_zone }}"      # 1.3.10.in-addr.arpa
"{{ '2001:db8:1::/48' | h42.powerdns_auth.reverse_zone }}"  # 1.0.0.0.8.b.d.0.1.0.0.2.ip6.arpa
```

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
