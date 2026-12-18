import asyncio


class TrackedTaskGroup(asyncio.TaskGroup):
    """A TaskGroup that can cancel its children before exiting, so teardown never waits on them."""

    def __init__(self) -> None:
        super().__init__()
        self._started: list[asyncio.Task] = []

    def create_task(self, coro, **kwargs) -> asyncio.Task:
        task = super().create_task(coro, **kwargs)
        self._started.append(task)
        return task

    def cancel_remaining(self) -> None:
        for task in self._started:
            if not task.done():
                task.cancel()
