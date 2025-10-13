"""Utilities for executing WebAssembly modules from the control pane.

The real UI wires a "wasm executor" callback into
:class:`helix.controlpane.ui_state.ControlPaneUIState` so approving a
suggestion can immediately trigger sandbox execution.  The helper exposed in
this module provides a concrete implementation of that callback that loads a
WebAssembly module with the Python `wasmtime` bindings and executes it through
WASI.

The executor concentrates the boilerplate required to set up a WASI store,
configure the desired standard IO plumbing, and invoke a module's entrypoint.
It intentionally avoids importing `wasmtime` at module import time so the rest
of the application can function even when the runtime is unavailable.  When the
runtime is missing the helper raises a clear ``RuntimeError`` instructing the
caller how to enable WebAssembly support.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Dict, Mapping, MutableMapping, Optional, Sequence
import logging
import os
import tempfile
import time

logger = logging.getLogger(__name__)

__all__ = ["WasmExecutionResult", "wasm_executor", "WasmExecutorError"]


class WasmExecutorError(RuntimeError):
    """Base exception for WebAssembly executor failures."""


@dataclass(slots=True)
class WasmExecutionResult:
    """Represents the outcome of running a WebAssembly module."""

    exit_code: int
    stdout: str
    stderr: str

    @property
    def succeeded(self) -> bool:
        """Return ``True`` when the module terminated successfully."""

        return self.exit_code == 0


def wasm_executor(
    module_path: str | os.PathLike[str],
    *,
    runtime: str = "wasmtime",
    entrypoint: Optional[str] = None,
    argv: Optional[Sequence[str]] = None,
    env: Optional[Mapping[str, str]] = None,
    preopened_dirs: Optional[Mapping[str, str | os.PathLike[str]]] = None,
) -> Callable[[str], WasmExecutionResult]:
    """Return a callable that executes a WebAssembly module using WASI.

    Parameters
    ----------
    module_path:
        Location of the ``.wasm`` module on disk.
    runtime:
        The Python runtime to use.  Currently only ``"wasmtime"`` is
        implemented.  The parameter exists so we can extend support to other
        runtimes such as ``wasmer`` without changing call sites.
    entrypoint:
        Name of the exported function to invoke.  When ``None`` the module's
        WASI ``_start`` function is executed.
    argv:
        Optional list of command line arguments passed to the module.
    env:
        Optional mapping of environment variables to expose to the module.
    preopened_dirs:
        Optional mapping of guest mount points to host directories to pre-open.

    Returns
    -------
    Callable[[str], WasmExecutionResult]
        A callable that accepts the source code to feed to ``stdin`` and
        executes the module, returning :class:`WasmExecutionResult` describing
        the exit status and captured output streams.
    """

    logger.info(
        "Initializing WASM executor",
        extra={
            "module_path": str(module_path),
            "runtime": runtime,
            "has_entrypoint": entrypoint is not None,
        },
    )

    path = Path(module_path).expanduser().resolve()
    if not path.exists():
        logger.error("WASM module not found", extra={"path": str(path)})
        raise FileNotFoundError(f"WebAssembly module not found: {path}")

    runtime_name = runtime.lower()
    if runtime_name != "wasmtime":
        raise WasmExecutorError(f"Unsupported WebAssembly runtime: {runtime}")

    try:  # Local import to avoid import errors when WebAssembly support is optional
        import wasmtime  # type: ignore
    except ImportError as exc:  # pragma: no cover - exercised in environments without wasmtime
        raise WasmExecutorError(
            "wasmtime runtime is not installed. Install it with 'pip install wasmtime'."
        ) from exc

    engine = wasmtime.Engine()
    module = wasmtime.Module.from_file(engine, str(path))
    linker = wasmtime.Linker(engine)
    linker.define_wasi()

    def _set_stdio_file(config: "wasmtime.WasiConfig", kind: str, file_path: str) -> None:
        """Apply a temporary file to the WASI configuration."""

        setter = getattr(config, f"set_{kind}_file", None)
        if callable(setter):
            setter(file_path)
            return

        # Older versions of wasmtime exposed stdio redirection as attributes.
        attribute = f"{kind}_file"
        if hasattr(config, attribute):
            setattr(config, attribute, file_path)
            return

        raise WasmExecutorError(
            f"wasmtime runtime does not support redirecting {kind}; upgrade to a newer release"
        )

    def _populate_env(config: "wasmtime.WasiConfig", variables: Mapping[str, str]) -> None:
        setter = getattr(config, "set_env", None)
        if callable(setter):
            for key, value in variables.items():
                setter(key, value)
            return

        # Fall back to assigning to the exposed dict on very old versions.
        if hasattr(config, "env") and isinstance(config.env, MutableMapping):  # type: ignore[attr-defined]
            config.env.update(variables)  # type: ignore[call-arg]
            return

        raise WasmExecutorError("wasmtime runtime does not allow configuring environment variables")

    def _populate_argv(config: "wasmtime.WasiConfig", args: Sequence[str]) -> None:
        setter = getattr(config, "set_argv", None)
        if callable(setter):
            setter(list(args))
            return

        if hasattr(config, "argv") and isinstance(config.argv, list):  # type: ignore[attr-defined]
            config.argv = list(args)  # type: ignore[assignment]
            return

        raise WasmExecutorError("wasmtime runtime does not allow configuring argv")

    def _run(code: str) -> WasmExecutionResult:
        logger.info(
            "Starting WASM execution",
            extra={"code_length": len(code), "module": str(path)},
        )

        start_time = time.time()
        wasi_config = wasmtime.WasiConfig()

        if argv:
            _populate_argv(wasi_config, argv)
        if env:
            _populate_env(wasi_config, env)
        if preopened_dirs:
            for guest_path, host_dir in preopened_dirs.items():
                wasi_config.preopen_dir(str(Path(host_dir)), str(guest_path))

        temp_paths: Dict[str, str] = {}
        try:
            stdout_tmp = tempfile.NamedTemporaryFile(delete=False)
            stdout_tmp.close()
            temp_paths["stdout"] = stdout_tmp.name
            _set_stdio_file(wasi_config, "stdout", stdout_tmp.name)

            stderr_tmp = tempfile.NamedTemporaryFile(delete=False)
            stderr_tmp.close()
            temp_paths["stderr"] = stderr_tmp.name
            _set_stdio_file(wasi_config, "stderr", stderr_tmp.name)

            if code:
                stdin_tmp = tempfile.NamedTemporaryFile(delete=False)
                stdin_tmp.write(code.encode("utf-8"))
                stdin_tmp.flush()
                stdin_tmp.close()
                temp_paths["stdin"] = stdin_tmp.name
                _set_stdio_file(wasi_config, "stdin", stdin_tmp.name)
            else:
                wasi_config.inherit_stdin()

            store = wasmtime.Store(engine)
            store.set_wasi(wasi_config)

            instance = linker.instantiate(store, module)
            exit_code = 0

            try:
                if entrypoint:
                    exports = instance.exports(store)
                    try:
                        func = exports[entrypoint]
                    except KeyError as exc:
                        raise WasmExecutorError(
                            f"entrypoint '{entrypoint}' not found in module exports"
                        ) from exc
                    if not isinstance(func, wasmtime.Func):
                        raise WasmExecutorError(
                            f"Export '{entrypoint}' is not callable; received {type(func)!r}"
                        )
                    func(store)
                else:
                    default = linker.get_default(store, "")
                    default(store)
            except Exception as exc:  # pylint: disable=broad-except
                exit_code = getattr(exc, "code", getattr(exc, "exit_code", 1)) or 1
                # Only swallow known WASI exit notifications.  Unexpected
                # exceptions are surfaced to the caller to aid debugging.
                if not hasattr(exc, "code") and not hasattr(exc, "exit_code"):
                    logger.error(
                        "WASM execution failed",
                        extra={
                            "error_type": type(exc).__name__,
                            "error": str(exc),
                        },
                        exc_info=True,
                    )
                    raise WasmExecutorError("WebAssembly execution failed") from exc

            stdout_data = Path(temp_paths["stdout"]).read_bytes().decode("utf-8", errors="replace")
            stderr_data = Path(temp_paths["stderr"]).read_bytes().decode("utf-8", errors="replace")
            elapsed_ms = (time.time() - start_time) * 1000

            logger.info(
                "WASM execution completed",
                extra={
                    "exit_code": exit_code,
                    "execution_time_ms": round(elapsed_ms, 2),
                    "stdout_length": len(stdout_data),
                    "stderr_length": len(stderr_data),
                },
            )

            return WasmExecutionResult(exit_code=exit_code, stdout=stdout_data, stderr=stderr_data)
        finally:
            for path_to_cleanup in temp_paths.values():
                try:
                    os.remove(path_to_cleanup)
                except OSError:
                    logger.warning("Failed to cleanup temp file", extra={"path": path_to_cleanup})

    return _run
