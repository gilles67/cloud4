#!/usr/bin/python
"""Ansible module: zone metadata of a PowerDNS Authoritative server."""

DOCUMENTATION = r"""
module: pdns_metadata
short_description: Manage the zone metadata of a PowerDNS Authoritative server
description:
  - Runs C(pdns-cli) on the managed host.
extends_documentation_fragment: h42.powerdns_auth.pdns_cli
options:
  zone:
    description: Name of the zone.
    type: str
    required: true
  kind:
    description: Kind of metadata, such as V(TSIG-ALLOW-DNSUPDATE).
    type: str
    required: true
  value:
    description: Values of the metadata. They replace the existing ones.
    type: list
    elements: str
  state:
    description: Whether the metadata exists. V(absent) deletes all its values.
    type: str
    choices: [present, absent]
    default: present
"""

EXAMPLES = r"""
- name: Allow Kea to update the zone
  h42.powerdns_auth.pdns_metadata:
    url: http://100.64.128.4:8081
    api_key: "{{ pdns_api_key }}"
    zone: user.example.h42
    kind: TSIG-ALLOW-DNSUPDATE
    value: [kea-ddns]
"""

from ansible_collections.h42.powerdns_auth.plugins.module_utils.pdns_cli import (
    create_module,
    run,
)


def main():
    module = create_module(
        {
            "zone": {"type": "str", "required": True},
            "kind": {"type": "str", "required": True},
            "value": {"type": "list", "elements": "str"},
            "state": {"type": "str", "choices": ["present", "absent"],
                      "default": "present"},
        },
        required_if=[("state", "present", ["value"])],
    )
    params = module.params
    target = [params["zone"], params["kind"]]

    if params["state"] == "absent":
        run(module, ["metadata", "delete"], values=target)
    run(module, ["metadata", "set"], values=[*target, *params["value"]])


if __name__ == "__main__":
    main()
