"""Application and scheduled service lifetimes for one server."""
import asyncio
from collections.abc import Set
from concurrent.futures import Future
from dataclasses import dataclass
from threading import Lock

from server.services.concurrent.scheduled_drain_service import ScheduledDrainService
from server.services.concurrent.scheduled_listener_service import ScheduledListenerService
from server.services.concurrent.scheduled_service import ScheduledService
from server.services.listener_service import ListenerService
from server.services.resource_service import ResourceService
from server.services.service import Service
from server.services.util.executor_service_extensions import safe_shutdown


class _ScheduledScope:
    """A dedicated asyncio loop keeps all callbacks on the service's executor."""

    def __init__(self, service: ScheduledService):
        self.executor = service.create_executor()
        self.worker = None
        self.ready = Future()
        self.closing = False

    async def start(self):
        self.worker = self.executor.submit(self._serve)
        # A failed thread initializer may complete the worker before it can
        # signal readiness. Propagate that failure into startup rollback.
        ready = asyncio.wrap_future(self.ready)
        worker = asyncio.wrap_future(self.worker)
        done, _ = await asyncio.wait((ready, worker), return_when=asyncio.FIRST_COMPLETED)
        if worker in done:
            worker.result()
        await ready

    def _serve(self):
        asyncio.run(self._wait_for_cleanup())

    async def _wait_for_cleanup(self):
        self.loop = asyncio.get_running_loop()
        self.stop = asyncio.Event()
        self.ready.set_result(None)
        if not self.closing:
            await self.stop.wait()
        # asyncio.run cancels and joins the scope's remaining tasks on exit.

    def submit(self, coroutine):
        return asyncio.run_coroutine_threadsafe(coroutine, self.loop)

    def cancel(self):
        self.closing = True
        if self.ready.done() and not self.worker.done():
            self.loop.call_soon_threadsafe(self.stop.set)


async def _supervise(jobs):
    """Wait for siblings to finish even when one fails, then report the failure."""
    results = await asyncio.gather(*jobs, return_exceptions=True)
    for result in results:
        if isinstance(result, BaseException):
            raise result


class ServiceManager:
    class StartResult:
        @dataclass(frozen=True)
        class Healthy:
            pass

        @dataclass(frozen=True)
        class Error:
            throwable: BaseException

        @dataclass(frozen=True)
        class Clean(Error):
            pass

        @dataclass(frozen=True)
        class Lingering(Error):
            shutdown_ex: BaseException
            pending: tuple[Service, ...]

    class ShutdownResult:
        @dataclass(frozen=True)
        class Clean:
            pass

        @dataclass(frozen=True)
        class AlreadyShutDown:
            pass

        @dataclass(frozen=True)
        class Report:
            errors: tuple[BaseException, ...]

    @classmethod
    def create(cls, services: Set[Service]):
        return cls(tuple(services))

    def __init__(self, services):
        self._services = services
        self._listeners = [s for s in services if isinstance(s, ListenerService)]
        self._scheduled = [s for s in services if isinstance(s, ScheduledService)]
        self._scheduled_listeners = [s for s in services if isinstance(s, ScheduledListenerService)]
        self._active_scopes = {}
        self._scheduled_errors = []
        self._shutdown_request = Future()
        self._shutdown_lock = Lock()
        self._shutdown_in_progress = False

    async def await_startup(self):
        started = []

        async def start(service):
            started.append(service)
            await service.startup()

        async def stop(service):
            await service.shutdown()
            started.remove(service)

        try:
            await _supervise(start(s) for s in self._services)
            await _supervise(s.signal_startup() for s in self._listeners)
            for service in self._scheduled:
                scope = _ScheduledScope(service)
                self._active_scopes[service] = scope
                await scope.start()
            await _supervise(self._signal_scheduled(s, s.signal_startup)
                             for s in self._scheduled_listeners)
            for service, scope in self._active_scopes.items():
                scope.submit(self._schedule_service(service, scope))
        except (Exception, asyncio.CancelledError) as error:
            await self._cleanup_threads(15, startup_failure=True)
            try:
                await _supervise(stop(s) for s in tuple(started))
            except (Exception, asyncio.CancelledError) as shutdown_error:
                return self.StartResult.Lingering(error, shutdown_error, tuple(started))
            return self.StartResult.Clean(error)
        return self.StartResult.Healthy()

    async def _signal_scheduled(self, service, signal):
        await asyncio.wrap_future(self._active_scopes[service].submit(signal()))

    async def _schedule_service(self, service, scope):
        try:
            await service.setup()
            drain = isinstance(service, ScheduledDrainService)
            while not scope.closing and (drain or not self._shutdown_request.done()):
                await service.run()
        except (Exception, asyncio.CancelledError) as error:
            if isinstance(error, asyncio.CancelledError) and scope.closing:
                return
            self._scheduled_errors.append(error)
            self.shutdown()

    def shutdown(self):
        """Thread-safe request from the application, a shutdown hook or a worker."""
        with self._shutdown_lock:
            if not self._shutdown_request.done():
                self._shutdown_request.set_result(None)

    async def await_shutdown(self, signal_timeout_secs=30, cleanup_timeout_secs=30,
                             shutdown_timeout_secs=30):
        await asyncio.shield(asyncio.wrap_future(self._shutdown_request))
        with self._shutdown_lock:
            if self._shutdown_in_progress:
                return self.ShutdownResult.AlreadyShutDown()
            self._shutdown_in_progress = True

        try:
            async with asyncio.timeout(signal_timeout_secs):
                await self._signal_shutdown()
        except TimeoutError as error:
            self._scheduled_errors.append(error)
        await self._cleanup_threads(cleanup_timeout_secs)
        try:
            async with asyncio.timeout(shutdown_timeout_secs):
                await self._shutdown_services()
        except TimeoutError as error:
            self._scheduled_errors.append(error)
        if self._scheduled_errors:
            return self.ShutdownResult.Report(tuple(self._scheduled_errors))
        return self.ShutdownResult.Clean()

    async def _report_failures(self, jobs):
        try:
            await _supervise(jobs)
        except asyncio.CancelledError as error:
            if asyncio.current_task().cancelling():
                raise
            self._scheduled_errors.append(error)
        except Exception as error:
            self._scheduled_errors.append(error)

    async def _signal_shutdown(self):
        await self._report_failures(s.signal_shutdown() for s in self._listeners)
        await self._report_failures(self._signal_scheduled(s, s.signal_shutdown)
                                    for s in self._scheduled_listeners)

    async def _cleanup_threads(self, timeout_secs, *, startup_failure=False):
        scopes = tuple(self._active_scopes.values())
        for scope in scopes:
            scope.cancel()
        per_executor = 15 if startup_failure else max(1, timeout_secs // max(1, len(scopes)))
        for scope in scopes:
            try:
                await safe_shutdown(scope.executor, scope.worker, per_executor)
            except Exception as error:
                self._scheduled_errors.append(error)
        pending = [asyncio.wrap_future(s.worker) for s in scopes
                   if s.worker is not None and not s.worker.done()]
        if pending:
            _, unfinished = await asyncio.wait(pending, timeout=timeout_secs)
            if unfinished:
                self._scheduled_errors.append(TimeoutError("Scheduled services failed to stop"))
        self._active_scopes.clear()

    async def _shutdown_services(self):
        await self._report_failures(s.shutdown() for s in self._services
                                    if not isinstance(s, ResourceService))
        await self._report_failures(s.shutdown() for s in self._services
                                    if isinstance(s, ResourceService))
