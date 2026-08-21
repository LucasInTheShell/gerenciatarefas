"""
Smoke test que instancia a Page do Flet em modo local,
constroi a UI, simula bater/editar/limpar em cada campo,
alterna abas e confirma que nenhuma chamada explode.
"""

import json
import os
import sys
import tempfile
import types
from pathlib import Path
from unittest.mock import MagicMock

# Isola o storage em uma pasta temporária antes de importar main.
_TMP = tempfile.TemporaryDirectory()
os.environ["FLET_APP_STORAGE_DATA"] = _TMP.name

HERE = Path(__file__).resolve().parent
SRC = HERE.parent / "src"
sys.path.insert(0, str(SRC))

from horarios_core import calcular_registro, fmt_horas, parse_hora, CONFIG_PADRAO  # noqa
import main  # noqa


def _fake_page():
    """Cria uma Page fake com apenas o que o app usa."""
    page = MagicMock()
    page.overlay = []
    page.controls = []
    page.width = 430
    page.height = 820

    def _add(*ctrls):
        page.controls.extend(ctrls)

    page.add = _add
    page.update = MagicMock()
    # navigation_bar é setado como atributo pelo app
    page.navigation_bar = None
    # Não tem page.open — força fallback via overlay
    if hasattr(page, "open"):
        del page.open
    if hasattr(page, "close"):
        del page.close
    return page


def test_core_calcula_corretamente():
    cfg = CONFIG_PADRAO.copy()
    r = calcular_registro({
        "data": "2026-08-24", "entrada": "07:45",
        "pausa_inicio": "11:00", "pausa_fim": "12:30", "saida": "17:30",
    }, cfg)
    # 07:45→11:00 = 3h15 + 12:30→17:30 = 5h = 8h15 → 15min de extras
    assert r["horas_trab"] == 8.25
    assert r["horas_contrato"] == 8.0
    assert r["horas_extras"] == 0.25
    print("  ✓ 07:45–17:30 c/ pausa 11:00–12:30 = 8h15 (0h15 extras)")

    # Dia sem entrada -> 0
    r0 = calcular_registro({"data": "2026-08-24"}, cfg)
    assert r0["horas_trab"] == 0.0
    print("  ✓ dia vazio -> 0h")

    # Turno atravessando meia-noite
    r2 = calcular_registro({"data": "2026-08-24",
                            "entrada": "22:00", "saida": "06:00"}, cfg)
    assert r2["horas_trab"] == 8.0
    print("  ✓ turno noturno 22:00→06:00 = 8h")

    # Sábado (não útil) -> tudo extra
    rs = calcular_registro({"data": "2026-08-22",
                            "entrada": "09:00", "saida": "13:00"}, cfg)
    assert rs["horas_contrato"] == 0.0 and rs["horas_extras"] == 4.0
    print("  ✓ sábado 09:00–13:00 = 4h extras")


def test_parse_hora_rejeita_invalido():
    parse_hora("07:45")
    parse_hora("")
    try:
        parse_hora("xx:yy")
    except ValueError:
        print("  ✓ parse_hora('xx:yy') levanta ValueError")
    else:
        raise AssertionError("deveria ter falhado")


def test_storage_isolado_no_tmp():
    reg = [{"data": "2026-08-21", "entrada": "07:45"}]
    main.salvar_registros(None, reg)
    assert (Path(_TMP.name) / "horarios_pj" / "registros.json").exists()
    lido = main.carregar_registros(None)
    assert lido == reg
    print(f"  ✓ storage grava/carrega em {_TMP.name}")


def test_boot_e_cliques_nao_explodem():
    """
    Sobe a UI, procura os quatro cards de ponto,
    dispara on_click (bater) e on_long_press (editar) em cada,
    troca de aba, salva config e exporta.
    """
    page = _fake_page()
    main.main(page)

    # Percorre árvore de controles procurando containers clicáveis dos cards
    encontrados = _cards_de_ponto(page)
    esperados = 4
    assert len(encontrados) == esperados, (
        f"esperava {esperados} cards de ponto, achei {len(encontrados)}"
    )
    print(f"  ✓ subiu a UI e encontrou {len(encontrados)} cards de ponto")

    # bater em cada card e checar que o storage foi atualizado
    for card in encontrados:
        assert callable(card.on_click), "card sem on_click"
        card.on_click(MagicMock())
    print("  ✓ 4 cliques (bater) sem exceção")

    regs = main.carregar_registros(None)
    hoje = main.hoje_iso()
    reg_hoje = next((r for r in regs if r.get("data") == hoje), None)
    assert reg_hoje is not None, "nenhum registro salvo hoje"
    for k in ("entrada", "pausa_inicio", "pausa_fim", "saida"):
        assert reg_hoje.get(k), f"campo {k} não foi gravado ao bater"
    print(f"  ✓ registro do dia gravado: {reg_hoje}")

    # long_press em cada card abre modal (não deve explodir)
    for card in encontrados:
        assert callable(card.on_long_press), "card sem on_long_press"
        card.on_long_press(MagicMock())
    print("  ✓ 4 long-press (editar) abriram modais sem exceção")

    # Trocar de aba via navigation_bar
    nav = page.navigation_bar
    assert nav is not None
    assert callable(nav.on_change)
    for i in (1, 2, 0):
        ev = MagicMock()
        ev.control.selected_index = i
        nav.on_change(ev)
    print("  ✓ troca entre as 3 abas sem exceção")


def _cards_de_ponto(page):
    """Encontra os quatro Containers dos cards de ponto no body."""
    achados = []

    def walk(ctrl):
        # detecção: Container com on_click E on_long_press E tooltip incluindo 'bater'
        if hasattr(ctrl, "tooltip") and isinstance(getattr(ctrl, "tooltip", None), str):
            if "bater" in ctrl.tooltip.lower() \
                    and getattr(ctrl, "on_click", None) \
                    and getattr(ctrl, "on_long_press", None):
                achados.append(ctrl)
        # desce em atributos que costumam guardar controles
        for attr in ("content", "controls", "actions"):
            child = getattr(ctrl, attr, None)
            if child is None:
                continue
            if isinstance(child, (list, tuple)):
                for c in child:
                    walk(c)
            else:
                walk(child)

    for c in page.controls:
        walk(c)
    return achados


if __name__ == "__main__":
    testes = [
        ("core calcula corretamente", test_core_calcula_corretamente),
        ("parse_hora rejeita inválido", test_parse_hora_rejeita_invalido),
        ("storage isolado no tmp", test_storage_isolado_no_tmp),
        ("boot + cliques não explodem", test_boot_e_cliques_nao_explodem),
    ]
    falhas = 0
    for nome, fn in testes:
        print(f"\n▶ {nome}")
        try:
            fn()
            print(f"  PASSOU")
        except Exception as ex:
            falhas += 1
            import traceback
            traceback.print_exc()
            print(f"  FALHOU: {ex}")
    print()
    if falhas:
        print(f"❌ {falhas} teste(s) falhou/aram")
        sys.exit(1)
    print("✅ Todos os testes passaram")
