#!/usr/bin/python
"""Ansible module: records of a PowerDNS Authoritative server."""

DOCUMENTATION = r"""
module: pdns_record
short_description: Manage the records of a PowerDNS Authoritative server
description:
  - Runs C(pdns-cli) on the managed host. The zone is found from the name.
  - An A or AAAA record also manages its PTR record.
extends_documentation_fragment: h42.powerdns_auth.pdns_cli
options:
  name:
    description: Full name of the record.
    type: str
    required: true
  type:
    description: Type of the record.
    type: str
    default: A
  value:
    description:
      - Values of the record. They replace the existing ones.
      - With O(state=absent), only these values are deleted. All of them if omitted.
    type: list
    elements: str
  ttl:
    description: Time to live in seconds. An existing one is kept if omitted.
    type: int
  ptr:
    description: Also manage the PTR record of an A or AAAA record.
    type: bool
    default: true
  force:
    description: Change a name managed by Kea.
    type: bool
    default: false
  state:
    description: Whether the record exists.
    type: str
    choices: [present, absent]
    default: present
"""

EXAMPLES = r"""
- name: Reserve the name of the recursor
  h42.powerdns_auth.pdns_record:
    url: http://100.64.128.4:8081
    api_key: "{{ pdns_api_key }}"
    name: pdns-recursor.app.rt0.example.h42
    value: 100.64.128.2
"""

from ansible_collections.h42.powerdns_auth.plugins.module_utils.pdns_cli import (
    create_module,
    run,
)


def main():
    module = create_module(
        {
            "name": {"type": "str", "required": True},
            "type": {"type": "str", "default": "A"},
            "value": {"type": "list", "elements": "str"},
            "ttl": {"type": "int"},
            "ptr": {"type": "bool", "default": True},
            "force": {"type": "bool", "default": False},
            "state": {"type": "str", "choices": ["present", "absent"],
                      "default": "present"},
        },
        required_if=[("state", "present", ["value"])],
    )
    params = module.params
    present = params["state"] == "present"

    options = []
    if not params["ptr"]:
        options.append("--no-ptr")
    if params["force"]:
        options.append("--force")
    if present and params["ttl"] is not None:
        options += ["--ttl", str(params["ttl"])]

    run(
        module,
        ["record", "set" if present else "delete"],
        options,
        [params["name"], params["type"], *(params["value"] or [])],
    )


if __name__ == "__main__":
    main()
