"""Only supported Android runtime option: the size of the upstream buffers."""
from types import SimpleNamespace
proxy_config = SimpleNamespace(buffer_size=256 * 1024)
