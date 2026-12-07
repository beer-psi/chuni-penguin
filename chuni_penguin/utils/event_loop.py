import sys


def get_loop_factory():
    try:
        if sys.platform == "win32":
            import winloop

            return winloop.new_event_loop

        import uvloop
    except ImportError:
        import asyncio

        return asyncio.new_event_loop
    else:
        return uvloop.new_event_loop
