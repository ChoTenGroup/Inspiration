"""Optional bidirectional delay for one *local* lab connection. No packet parsing or recording."""
import asyncio
from contextlib import contextmanager
import threading

# Fixed loopback endpoints only. Used by verify.py to compare two riders on the same trip.
PORT = 25674


async def flow(source, target, seconds):
    clock = asyncio.get_running_loop()
    pending = asyncio.Queue(maxsize=128)

    async def collect():
        while True:
            chunk = await source.read(65536)
            await pending.put((clock.time() + seconds, chunk))
            if not chunk:
                return

    task = asyncio.create_task(collect())
    try:
        while True:
            due, chunk = await pending.get()
            if not chunk:
                return
            await asyncio.sleep(max(0, due - clock.time()))
            target.write(chunk)
            await target.drain()
    finally:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)


@contextmanager
def delayed(milliseconds):
    if not milliseconds:
        yield
        return
    if not 0 < milliseconds <= 500:
        raise ValueError("Expected 1-500 ms local round-trip delay")
    # We only need TCP streams. A selector also avoids pending IOCP reads holding
    # the Windows proactor open when an isolated game JVM is closed at teardown.
    loop = asyncio.SelectorEventLoop()
    seconds = milliseconds / 2000

    async def join(client, reply):
        remote = None
        tasks = []
        try:
            server, remote = await asyncio.open_connection("127.0.0.1", 25672)
            tasks = [asyncio.create_task(flow(client, remote, seconds)),
                     asyncio.create_task(flow(server, reply, seconds))]
            await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        except ConnectionError:
            # Either endpoint may be closed first during server shutdown.
            pass
        finally:
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
            reply.transport.abort()
            if remote:
                remote.transport.abort()

    async def finish():
        listener.close()
        await listener.wait_closed()
        tasks = asyncio.all_tasks() - {asyncio.current_task()}
        for t in tasks:
            t.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)

    listener = loop.run_until_complete(asyncio.start_server(join, "127.0.0.1", PORT))
    thread = threading.Thread(target=loop.run_forever, daemon=True)
    thread.start()
    try:
        yield
    finally:
        loop.call_soon_threadsafe(loop.stop)
        thread.join()
        loop.run_until_complete(finish())
        loop.close()
