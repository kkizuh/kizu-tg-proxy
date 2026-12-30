import asyncio
from contextlib import contextmanager

class ClientStreamProtocol(asyncio.StreamReaderProtocol):
    def __init__(self, client_cb):
        super().__init__(asyncio.StreamReader(), client_cb)
        self.cancel_setup = None

    def eof_received(self):
        keep_open = super().eof_received()
        if self.cancel_setup is not None:
            self.cancel_setup(False)
        return keep_open

    def connection_lost(self, exc):
        super().connection_lost(exc)
        if self.cancel_setup is not None:
            self.cancel_setup(True)


@contextmanager
def client_setup(reader, writer):
    """Cancel an upstream dial when its client leaves, without reading client bytes."""
    if reader.at_eof() or writer.is_closing():
        raise asyncio.CancelledError()
    protocol = writer.transport.get_protocol()
    if not isinstance(protocol, ClientStreamProtocol):
        yield
        return

    task = asyncio.current_task()

    def cancel(lost):
        if lost or reader.at_eof():
            protocol.cancel_setup = None
            task.cancel()

    protocol.cancel_setup = cancel
    try:
        yield
    finally:
        protocol.cancel_setup = None


def abort_transport(transport):
    transport.abort()
