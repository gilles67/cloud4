"""Options shared by all the modules."""


class ModuleDocFragment:
    DOCUMENTATION = r"""
options:
  url:
    description: URL of the API.
    type: str
    required: true
  api_key:
    description: Key of the API.
    type: str
    required: true
  executable:
    description: Path of C(pdns-cli).
    type: path
    default: /usr/local/bin/pdns-cli
"""
