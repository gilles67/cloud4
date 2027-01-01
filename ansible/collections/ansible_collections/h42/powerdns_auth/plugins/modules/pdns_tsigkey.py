#!/usr/bin/python
"""Ansible module: TSIG keys of a PowerDNS Authoritative server."""

DOCUMENTATION = r"""
module: pdns_tsigkey
short_description: Manage the TSIG keys of a PowerDNS Authoritative server
description:
  - Runs C(pdns-cli) on the managed host. The secret is never returned.
extends_documentation_fragment: h42.powerdns_auth.pdns_cli
options:
  name:
    description: Name of the key.
    type: str
    required: true
  algorithm:
    description: Algorithm of the key.
    type: str
    default: hmac-sha256
  secret:
    description:
      - Secret in base64. It replaces a different existing one.
      - If omitted, the server generates it when the key is created.
    type: str
  state:
    description: Whether the key exists.
    type: str
    choices: [present, absent]
    default: present
"""

EXAMPLES = r"""
- name: Install the key of Kea DDNS
  h42.powerdns_auth.pdns_tsigkey:
    url: http://100.64.128.4:8081
    api_key: "{{ pdns_api_key }}"
    name: kea-ddns
    secret: "{{ kea_ddns_secret }}"
"""

from ansible_collections.h42.powerdns_auth.plugins.module_utils.pdns_cli import (
    create_module,
    run,
)


def main():
    module = create_module(
        {
            "name": {"type": "str", "required": True},
            "algorithm": {"type": "str", "default": "hmac-sha256"},
            "secret": {"type": "str", "no_log": True},
            "state": {"type": "str", "choices": ["present", "absent"],
                      "default": "present"},
        },
    )
    params = module.params
    values = [params["name"]]

    if params["state"] == "absent":
        run(module, ["tsig", "delete"], values=values)

    options = ["--algorithm", params["algorithm"]]
    if params["secret"] is None:
        run(module, ["tsig", "create"], options, values)
    run(module, ["tsig", "import"], [*options, "--replace"], values,
        stdin=params["secret"])


if __name__ == "__main__":
    main()
