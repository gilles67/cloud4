"""Ansible filter: name of the reverse DNS zone of a network."""

DOCUMENTATION = r"""
name: reverse_zone
short_description: Name of the reverse DNS zone of an IPv4 or IPv6 network
version_added: 1.1.0
description:
  - Converts a network into the name of its reverse zone, without the final dot.
  - The address of a host in the network is accepted, such as V(10.3.1.254/24).
  - Each part of a reverse name holds 8 bits in IPv4 and 4 bits in IPv6. A
    prefix length that is not a multiple of this is refused, because no single
    zone matches the network.
positional: _input
options:
  _input:
    description: Network with its prefix length.
    type: str
    required: true
"""

EXAMPLES = r"""
# 1.3.10.in-addr.arpa
- ansible.builtin.debug:
    msg: "{{ '10.3.1.0/24' | h42.powerdns_auth.reverse_zone }}"

# 1.0.0.0.8.b.d.0.1.0.0.2.ip6.arpa
- ansible.builtin.debug:
    msg: "{{ '2001:db8:1::/48' | h42.powerdns_auth.reverse_zone }}"

# Several networks
- ansible.builtin.debug:
    msg: "{{ networks | map('h42.powerdns_auth.reverse_zone') | list }}"
"""

RETURN = r"""
_value:
  description: Name of the reverse zone.
  type: str
"""

import ipaddress

from ansible.errors import AnsibleFilterError


def reverse_zone(value):
    text = str(value).strip()
    # Without a prefix length, Python would silently use /32 or /128
    if "/" not in text:
        raise AnsibleFilterError(f"reverse_zone: no prefix length in {text!r}")
    try:
        network = ipaddress.ip_network(text, strict=False)
    except ValueError as error:
        raise AnsibleFilterError(f"reverse_zone: {error}") from error

    bits = 8 if network.version == 4 else 4
    if network.prefixlen == 0 or network.prefixlen % bits:
        raise AnsibleFilterError(
            f"reverse_zone: no single reverse zone for {text}: the prefix length"
            f" of an IPv{network.version} network must be a multiple of {bits}"
        )

    # Full reverse name of the first address, without its host part
    labels = network.network_address.reverse_pointer.split(".")
    host_labels = (network.max_prefixlen - network.prefixlen) // bits
    return ".".join(labels[host_labels:])


class FilterModule:
    def filters(self):
        return {"reverse_zone": reverse_zone}
