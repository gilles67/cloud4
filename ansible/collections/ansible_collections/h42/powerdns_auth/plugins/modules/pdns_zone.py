#!/usr/bin/python
"""Ansible module: zones of a PowerDNS Authoritative server."""

DOCUMENTATION = r"""
module: pdns_zone
short_description: Manage the zones of a PowerDNS Authoritative server
description:
  - Runs C(pdns-cli) on the managed host.
extends_documentation_fragment: h42.powerdns_auth.pdns_cli
options:
  name:
    description: Name of the zone.
    type: str
    required: true
  nameservers:
    description:
      - Name servers of the zone. Required to create it.
      - Used at creation only. Use M(h42.powerdns_auth.pdns_record) to change the NS records later.
    type: list
    elements: str
  kind:
    description: Kind of the zone. An existing zone is changed if it differs.
    type: str
    choices: [Native, Primary]
    default: Native
  force:
    description: Required to delete a zone, with all its records.
    type: bool
    default: false
  state:
    description: Whether the zone exists.
    type: str
    choices: [present, absent]
    default: present
"""

EXAMPLES = r"""
- name: Create the zone of the servers
  h42.powerdns_auth.pdns_zone:
    url: http://100.64.128.4:8081
    api_key: "{{ pdns_api_key }}"
    name: server.example.h42
    nameservers: [pdns-auth.app.rt0.example.h42]
"""

from ansible_collections.h42.powerdns_auth.plugins.module_utils.pdns_cli import (
    create_module,
    run,
)


def main():
    module = create_module(
        {
            "name": {"type": "str", "required": True},
            "nameservers": {"type": "list", "elements": "str"},
            "kind": {"type": "str", "choices": ["Native", "Primary"],
                     "default": "Native"},
            "force": {"type": "bool", "default": False},
            "state": {"type": "str", "choices": ["present", "absent"],
                      "default": "present"},
        },
        required_if=[("state", "present", ["nameservers"])],
    )
    params = module.params

    if params["state"] == "absent":
        options = ["--force"] if params["force"] else []
        run(module, ["zone", "delete"], options, [params["name"]])

    options = ["--kind", params["kind"], "--update"]
    for server in params["nameservers"]:
        options.append(f"--nameserver={server}")
    run(module, ["zone", "create"], options, [params["name"]])


if __name__ == "__main__":
    main()
