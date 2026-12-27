from __future__ import annotations

import json
import math
import time
from pathlib import Path


class CronometroService:
    """Keep elapsed time across navigation and process restarts."""

    def __init__(self, storage: str | Path | None = None) -> None:
        self._storage = Path(storage) if storage is not None else None
        self._acumulado = 0.0
        self._inicio: float | None = None
        self._inicio_persistido: float | None = None
        if self._storage is not None:
            self._carregar()

    def _carregar(self) -> None:
        try:
            data = json.loads(self._storage.read_text(encoding="utf-8"))
            acumulado = float(data["acumulado"])
            inicio = data["inicio"]
            if not math.isfinite(acumulado) or acumulado < 0:
                return
            if inicio is not None:
                inicio = float(inicio)
                if not math.isfinite(inicio) or inicio < 0:
                    return
        except (OSError, ValueError, TypeError, KeyError):
            return
        self._acumulado = acumulado
        if inicio is not None:
            agora = time.time()
            self._acumulado += max(0.0, agora - inicio)
            self._inicio = time.monotonic()
            self._inicio_persistido = agora

    def _salvar(self) -> None:
        if self._storage is None:
            return
        self._storage.parent.mkdir(parents=True, exist_ok=True)
        temporario = self._storage.with_suffix(".tmp")
        temporario.write_text(
            json.dumps({"acumulado": self._acumulado, "inicio": self._inicio_persistido}),
            encoding="utf-8",
        )
        temporario.replace(self._storage)

    @property
    def rodando(self) -> bool:
        return self._inicio is not None

    def iniciar(self) -> None:
        if self._inicio is None:
            self._inicio = time.monotonic()
            self._inicio_persistido = time.time()
            self._salvar()

    def _elapsed_running(self) -> float:
        if self._inicio is None:
            return 0.0
        elapsed = max(0.0, time.monotonic() - self._inicio)
        if self._storage is not None and self._inicio_persistido is not None:
            # Device suspension may stop the monotonic clock. Wall time includes sleep.
            elapsed = max(elapsed, time.time() - self._inicio_persistido)
        return elapsed

    def pausar(self) -> None:
        if self._inicio is not None:
            self._acumulado += self._elapsed_running()
            self._inicio = None
            self._inicio_persistido = None
            self._salvar()

    def zerar(self) -> None:
        self._acumulado = 0.0
        self._inicio = None
        self._inicio_persistido = None
        self._salvar()

    def segundos(self) -> int:
        total = self._acumulado
        if self._inicio is not None:
            total += self._elapsed_running()
        return max(0, int(total))

    def minutos_para_registro(self) -> int:
        segundos = self.segundos()
        if segundos <= 0:
            return 0
        return max(1, (segundos + 30) // 60)

    def texto(self) -> str:
        total = self.segundos()
        horas, resto = divmod(total, 3600)
        minutos, segundos = divmod(resto, 60)
        return f"{horas:02d}:{minutos:02d}:{segundos:02d}"
