# -*- coding: utf-8 -*-
"""Filters used by the app-technitium-setup role.

They turn the inventory (system.network.iface, application.technitium) into
parameters of the effectivelywild.technitium_dns modules. Comparing them with
the server state is left to those modules.

Standard library only: these filters run on the control node.
"""

import ipaddress
import re

from ansible.errors import AnsibleFilterError

_LEASE_RE = re.compile(r"(\d+)\s*([dhm])")

# Lists that the settings module clears with clear_<key>: true, not with []
_CLEARABLE_SETTINGS = ("forwarders", "blockListUrls", "recursionNetworkACL")


def _lease_time(value):
    """Parse '1d', '12h', '10m', '1d12h' or a number of seconds."""
    if isinstance(value, int):
        minutes = value // 60
    else:
        text = str(value).strip().lower()
        if text.isdigit():
            minutes = int(text) // 60
        else:
            parts = _LEASE_RE.findall(text)
            if not parts or "".join(n + u for n, u in parts) != text.replace(" ", ""):
                raise AnsibleFilterError("invalid DHCP lease_time: %r" % value)
            factor = {"d": 1440, "h": 60, "m": 1}
            minutes = sum(int(n) * factor[u] for n, u in parts)
    if minutes < 1:
        raise AnsibleFilterError("DHCP lease_time must be at least 1 minute: %r" % value)
    return {
        "leaseTimeDays": minutes // 1440,
        "leaseTimeHours": (minutes % 1440) // 60,
        "leaseTimeMinutes": minutes % 60,
    }


def _mac(value):
    digits = re.sub(r"[^0-9a-fA-F]", "", str(value))
    if len(digits) != 12:
        raise AnsibleFilterError("invalid MAC address: %r" % value)
    return "-".join(digits[i:i + 2] for i in range(0, 12, 2)).upper()


def _relayed_ifaces(ifaces, relay_ip):
    """Yield (name, iface_conf, interface) for bridges relayed to relay_ip."""
    relay_ip = str(relay_ip).split("/")[0]
    for name in sorted((ifaces or {}).keys()):
        conf = ifaces[name] or {}
        dhcp = conf.get("dhcp_server") or {}
        if str(dhcp.get("relay", "")).split("/")[0] != relay_ip:
            continue
        addresses = [ip.get("address") for ip in conf.get("ip", []) if ip.get("address")]
        v4 = [ipaddress.ip_interface(a) for a in addresses
              if ipaddress.ip_interface(a).version == 4]
        if not v4:
            raise AnsibleFilterError(
                "interface %s relays DHCP to %s but has no IPv4 address" % (name, relay_ip))
        yield name, conf, v4[0]


def technitium_relay_networks(ifaces, relay_ip):
    """IPv4 networks of the bridges whose DHCP is relayed to the pod."""
    return [str(itf.network) for _, _, itf in _relayed_ifaces(ifaces, relay_ip)]


def technitium_dhcp_scopes(ifaces, relay_ip, defaults=None, overrides=None):
    """Build one DHCP scope per bridge relayed to the pod.

    Scope options come from system.network.iface.<bridge>.dhcp_server, with
    the same keys as the systemd-networkd DHCP server (pool_offset,
    pool_size, lease_time, dns, domain) plus search, dns_updates, exclusions
    and reservations. 'overrides' (application.technitium.dhcp.scopes.<bridge>)
    wins over both.

    Returns a list of {name, domain, params}; 'params' are the arguments of
    effectivelywild.technitium_dns.technitium_dns_set_dhcp_scope.
    """
    defaults = defaults or {}
    overrides = overrides or {}
    pod_ip = str(relay_ip).split("/")[0]
    scopes = []
    for name, conf, itf in _relayed_ifaces(ifaces, relay_ip):
        opts = dict(defaults)
        opts.update({k: v for k, v in (conf.get("dhcp_server") or {}).items() if k != "relay"})
        opts.update(overrides.get(name) or {})

        net = itf.network
        hosts = net.num_addresses
        offset = int(opts.get("pool_offset", 10))
        size = opts.get("pool_size")
        size = int(size) if size is not None else hosts - offset - 10
        if offset < 1 or size < 1 or offset + size > hosts - 1:
            raise AnsibleFilterError(
                "DHCP pool of %s (offset %d, size %d) does not fit in %s" % (name, offset, size, net))
        start = net.network_address + offset
        end = net.network_address + offset + size - 1
        domain = opts.get("domain") or ""

        params = {
            "startingAddress": str(start),
            "endingAddress": str(end),
            "subnetMask": str(net.netmask),
            "routerAddress": str(itf.ip),
            "useThisDnsServer": False,
            "dnsServers": [str(d) for d in opts.get("dns", [pod_ip])],
            "domainName": domain,
            "domainSearchList": [str(d) for d in opts.get("search", [domain] if domain else [])],
            "dnsUpdates": bool(opts.get("dns_updates", bool(domain))),
            # ICMP ping check needs raw sockets: the container has no capability
            "pingCheckEnabled": False,
        }
        params.update(_lease_time(opts.get("lease_time", "1d")))

        exclusions = []
        if start <= itf.ip <= end:
            exclusions.append({"startingAddress": str(itf.ip), "endingAddress": str(itf.ip)})
        for exc in opts.get("exclusions", []):
            exclusions.append({"startingAddress": str(exc["start"]),
                               "endingAddress": str(exc.get("end", exc["start"]))})
        params["exclusions"] = exclusions

        leases = []
        for res in opts.get("reservations", []):
            ip = ipaddress.ip_address(str(res["ip"]))
            if ip not in net:
                raise AnsibleFilterError("reservation %s is outside %s (%s)" % (ip, net, name))
            # hostName and comments always set: the module would send "None"
            leases.append({
                "hostName": str(res.get("host", "")),
                "hardwareAddress": _mac(res["mac"]),
                "address": str(ip),
                "comments": str(res.get("comment", "")).replace("|", "/"),
            })
        params["reservedLeases"] = leases

        scopes.append({"name": opts.get("name", name), "domain": domain, "params": params})
    return scopes


def technitium_settings_args(desired, supported):
    """Check and prepare the arguments of technitium_dns_set_server_settings.

    Unknown keys fail early. An empty list for forwarders, blockListUrls or
    recursionNetworkACL becomes clear_<key>: true, as the module requires.
    """
    desired = dict(desired or {})
    unknown = sorted(set(desired) - set(supported))
    if unknown:
        raise AnsibleFilterError(
            "unsupported Technitium settings: %s (supported: %s)"
            % (", ".join(unknown), ", ".join(sorted(supported))))
    for key in _CLEARABLE_SETTINGS:
        if key in desired and isinstance(desired[key], (list, tuple)) and not desired[key]:
            del desired[key]
            desired["clear_" + key] = True
    return desired


class FilterModule(object):
    def filters(self):
        return {
            "technitium_relay_networks": technitium_relay_networks,
            "technitium_dhcp_scopes": technitium_dhcp_scopes,
            "technitium_settings_args": technitium_settings_args,
        }
