import json
import math

import pytest

from pioneiro_pro.database import Database
from pioneiro_pro.repositories import AtividadeRepository
from pioneiro_pro.services import BackupService, ExportacaoService, ProximidadeService
from pioneiro_pro.services.cronometro_service import CronometroService


@pytest.mark.parametrize("payload", [[], None, 3, {"formato": "pioneiro-pro-backup", "versao": 1, "dados": {"atividades": []}}])
def test_backup_invalido_preserva_dados(tmp_path, payload):
    db = Database(tmp_path / "app.db")
    db.initialize()
    repo = AtividadeRepository(db)
    repo.criar("2026-12-27", "ministerio", 60)
    backup = BackupService(db)
    raw = json.dumps(payload).encode()
    assert not backup.eh_backup_protegido(raw)
    with pytest.raises(ValueError):
        backup.restaurar_bytes(raw)
    assert repo.listar()[0]["minutos"] == 60


def test_backup_com_registro_invalido_nao_apaga_dados(tmp_path):
    db = Database(tmp_path / "app.db")
    db.initialize()
    repo = AtividadeRepository(db)
    repo.criar("2026-12-27", "ministerio", 60)
    backup = BackupService(db)
    payload = json.loads(backup.exportar_bytes())
    payload["dados"]["atividades"] = [None]
    with pytest.raises(ValueError):
        backup.restaurar_bytes(json.dumps(payload).encode())
    assert len(repo.listar()) == 1


def test_timer_sobrevive_reabertura_e_pausa(tmp_path, monkeypatch):
    clock = {"wall": 1000.0, "mono": 50.0}
    monkeypatch.setattr("pioneiro_pro.services.cronometro_service.time.time", lambda: clock["wall"])
    monkeypatch.setattr("pioneiro_pro.services.cronometro_service.time.monotonic", lambda: clock["mono"])
    path = tmp_path / "timer.json"
    timer = CronometroService(path)
    timer.iniciar()
    clock.update(wall=1120.0, mono=170.0)
    timer = CronometroService(path)
    assert timer.rodando
    assert timer.segundos() == 120
    timer.pausar()
    clock.update(wall=1180.0, mono=230.0)
    assert CronometroService(path).segundos() == 120
    timer.zerar()
    assert CronometroService(path).segundos() == 0


def test_distancia_antipodal():
    assert math.isclose(ProximidadeService.distancia_metros(0, 0, 0, 180), math.pi * 6371000)


def test_csv_neutraliza_formula(tmp_path):
    db = Database(tmp_path / "app.db")
    db.initialize()
    repo = AtividadeRepository(db)
    repo.criar("2026-12-27", "ministerio", 60, "=1+1")
    assert "'=1+1" in ExportacaoService(repo).relatorio_csv().decode("utf-8-sig")
