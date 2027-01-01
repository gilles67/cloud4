"""Run pdns-cli for the pdns_* modules. The rules are in pdns-cli only."""

import json

from ansible.module_utils.basic import AnsibleModule

COMMON_ARGS = {
    "executable": {"type": "path", "default": "/usr/local/bin/pdns-cli"},
}


def create_module(argument_spec, **kwargs):
    return AnsibleModule(
        argument_spec=argument_spec | COMMON_ARGS, supports_check_mode=True, **kwargs
    )


def run(module, action, options=(), values=(), stdin=None):
    """Run one command and end the module with its result."""
    command = [module.params["executable"], *action, "--json", *options]
    if module.check_mode:
        command.append("--check")
    # After "--", a value that starts with a dash is not an option
    command += ["--", *values]

    code, out, err = module.run_command(command, data=stdin)
    try:
        result = json.loads(out)
    except ValueError:
        module.fail_json(msg=f"pdns-cli failed: {err.strip() or out.strip()}", rc=code)
    if code:
        module.fail_json(msg=result.get("error", "pdns-cli failed"), rc=code)
    for warning in result.pop("warnings", []):
        module.warn(warning)
    module.exit_json(**result)
