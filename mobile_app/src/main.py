"""
Horários PJ — app mobile (Flet 0.80+).
Rodar em desktop:  flet run src/main.py
Gerar APK Android: flet build apk  (dentro de mobile_app/)
"""

import json
import os
from datetime import date, datetime
from pathlib import Path

import flet as ft

from horarios_core import (
    CONFIG_PADRAO,
    calcular_registro,
    fmt_horas,
    parse_hora,
    resumo_periodo,
)


KEY_REGISTROS = "horarios.registros.v1"
KEY_CONFIG = "horarios.config.v1"

DIAS_SEMANA_CURTO = ["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"]
DIAS_SEMANA_LONGO = [
    "Segunda", "Terça", "Quarta", "Quinta", "Sexta", "Sábado", "Domingo"
]

# Paleta
CLR_BG = "#0F1420"
CLR_SURFACE = "#171C2A"
CLR_SURFACE_2 = "#1F2637"
CLR_BORDER = "#2A3145"
CLR_TEXT = "#E7EAF2"
CLR_MUTED = "#8B92A8"
CLR_PRIMARY = "#6C8DFF"
CLR_ENTRADA = "#22C55E"   # verde
CLR_PAUSA = "#F59E0B"     # âmbar
CLR_VOLTA = "#3B82F6"     # azul
CLR_SAIDA = "#EF4444"     # vermelho
CLR_EXTRA = "#10B981"


# ---------------------- Persistência ----------------------

def carregar_registros(page: ft.Page):
    try:
        raw = page.client_storage.get(KEY_REGISTROS)
        if raw:
            return json.loads(raw)
    except Exception:
        pass
    return []


def salvar_registros(page: ft.Page, registros):
    page.client_storage.set(KEY_REGISTROS, json.dumps(registros, ensure_ascii=False))


def carregar_config(page: ft.Page):
    cfg = CONFIG_PADRAO.copy()
    try:
        raw = page.client_storage.get(KEY_CONFIG)
        if raw:
            cfg.update(json.loads(raw))
    except Exception:
        pass
    return cfg


def salvar_config(page: ft.Page, cfg):
    page.client_storage.set(KEY_CONFIG, json.dumps(cfg, ensure_ascii=False))


# ---------------------- Utilidades ----------------------

def hoje_iso():
    return date.today().strftime("%Y-%m-%d")


def agora_hm():
    return datetime.now().strftime("%H:%M")


def data_por_extenso(data_iso: str) -> str:
    try:
        d = datetime.strptime(data_iso, "%Y-%m-%d").date()
        return f"{DIAS_SEMANA_LONGO[d.weekday()]}, {d.strftime('%d/%m/%Y')}"
    except Exception:
        return data_iso


def achar_registro(registros, data_iso):
    for r in registros:
        if r.get("data") == data_iso:
            return r
    return None


def upsert_registro(registros, novo):
    for i, r in enumerate(registros):
        if r.get("data") == novo["data"]:
            registros[i] = novo
            return
    registros.append(novo)
    registros.sort(key=lambda r: r.get("data", ""))


def diretorio_export():
    """Pasta padrão para salvar exportações (Documents no PC, storage no Android)."""
    home = Path.home()
    for candidato in [home / "Documents", home / "Documentos", home]:
        try:
            candidato.mkdir(parents=True, exist_ok=True)
            return candidato
        except Exception:
            continue
    return Path(".")


# ---------------------- Componentes visuais ----------------------

def borda(w=1, c=CLR_BORDER):
    """Retorna uma borda em todos os lados, compatível com Flet 0.80+."""
    side = ft.BorderSide(w, c)
    return ft.Border(top=side, right=side, bottom=side, left=side)


def card(content, padding=16, bg=CLR_SURFACE):
    return ft.Container(
        content=content,
        padding=padding,
        border_radius=16,
        bgcolor=bg,
        border=borda(),
    )


def stat(label, valor, cor=CLR_TEXT, size_valor=18):
    return ft.Column(
        [
            ft.Text(label, size=11, color=CLR_MUTED,
                    weight=ft.FontWeight.W_500),
            ft.Text(valor, size=size_valor, color=cor,
                    weight=ft.FontWeight.BOLD),
        ],
        spacing=2,
        horizontal_alignment=ft.CrossAxisAlignment.START,
    )


def secao_titulo(icon, texto):
    return ft.Row(
        [
            ft.Icon(icon, size=18, color=CLR_PRIMARY),
            ft.Text(texto, size=14, weight=ft.FontWeight.BOLD, color=CLR_TEXT),
        ],
        spacing=8,
    )


# ---------------------- App ----------------------

def main(page: ft.Page):
    page.title = "Horários PJ"
    page.theme_mode = ft.ThemeMode.DARK
    page.bgcolor = CLR_BG
    page.padding = 0
    page.window_width = 430
    page.window_height = 820
    page.fonts = {}
    page.theme = ft.Theme(
        color_scheme_seed=CLR_PRIMARY,
        use_material3=True,
    )

    state = {
        "registros": carregar_registros(page),
        "config": carregar_config(page),
        "data_atual": hoje_iso(),
        "mes_atual": hoje_iso()[:7],
    }

    # ---- Toast ----
    def toast(msg, ok=True):
        cor = CLR_EXTRA if ok else CLR_SAIDA
        page.open(ft.SnackBar(
            content=ft.Text(msg, color="#0B0F19", weight=ft.FontWeight.BOLD),
            bgcolor=cor,
            behavior=ft.SnackBarBehavior.FLOATING,
        ))

    # ============================================================
    #                   ABA HOJE
    # ============================================================
    lbl_data = ft.Text(size=15, weight=ft.FontWeight.W_600, color=CLR_TEXT)
    lbl_data_sub = ft.Text(size=11, color=CLR_MUTED)

    campos_ponto = {
        "entrada": ft.TextField(label="Entrada", hint_text="HH:MM",
                                border_color=CLR_BORDER, dense=True),
        "pausa_inicio": ft.TextField(label="Pausa início", hint_text="HH:MM",
                                     border_color=CLR_BORDER, dense=True),
        "pausa_fim": ft.TextField(label="Pausa fim", hint_text="HH:MM",
                                  border_color=CLR_BORDER, dense=True),
        "saida": ft.TextField(label="Saída", hint_text="HH:MM",
                              border_color=CLR_BORDER, dense=True),
    }
    for tf in campos_ponto.values():
        tf.width = None
        tf.expand = True
    campo_obs = ft.TextField(label="Observação", multiline=True,
                             min_lines=1, max_lines=3, border_color=CLR_BORDER)

    lbl_trab_dia = ft.Text("00:00", size=48, weight=ft.FontWeight.BOLD,
                           color=CLR_TEXT)
    lbl_trab_sub = ft.Text("Trabalhado hoje", size=12, color=CLR_MUTED)
    lbl_contrato_dia = ft.Text("00:00", size=16, weight=ft.FontWeight.BOLD,
                               color=CLR_TEXT)
    lbl_extras_dia = ft.Text("00:00", size=16, weight=ft.FontWeight.BOLD,
                             color=CLR_EXTRA)

    # Botões de ponto — mostram o horário já batido
    def botao_ponto(label, campo, icon, cor):
        subtitulo = ft.Text("--:--", size=14, weight=ft.FontWeight.BOLD,
                            color=CLR_MUTED)

        def on_click(_):
            bater(campo)

        container = ft.Container(
            content=ft.Column(
                [
                    ft.Row(
                        [
                            ft.Container(
                                content=ft.Icon(icon, size=18, color=cor),
                                padding=8,
                                border_radius=999,
                                bgcolor=cor + "22",
                            ),
                            ft.Text(label, size=13, color=CLR_TEXT,
                                    weight=ft.FontWeight.W_600),
                        ],
                        spacing=8,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                    subtitulo,
                ],
                spacing=10,
            ),
            padding=14,
            border_radius=14,
            bgcolor=CLR_SURFACE_2,
            border=borda(),
            ink=True,
            on_click=on_click,
            expand=True,
        )
        return container, subtitulo

    btn_entrada_c, btn_entrada_sub = botao_ponto("Entrada", "entrada",
                                                  ft.Icons.LOGIN_ROUNDED,
                                                  CLR_ENTRADA)
    btn_pausa_c, btn_pausa_sub = botao_ponto("Pausa", "pausa_inicio",
                                              ft.Icons.PAUSE_CIRCLE_ROUNDED,
                                              CLR_PAUSA)
    btn_volta_c, btn_volta_sub = botao_ponto("Volta", "pausa_fim",
                                              ft.Icons.PLAY_CIRCLE_ROUNDED,
                                              CLR_VOLTA)
    btn_saida_c, btn_saida_sub = botao_ponto("Saída", "saida",
                                              ft.Icons.LOGOUT_ROUNDED,
                                              CLR_SAIDA)

    # Manual editor colapsável
    editor_manual = ft.Container(
        content=ft.Column(
            [
                ft.Row([campos_ponto["entrada"], campos_ponto["pausa_inicio"]],
                       spacing=8),
                ft.Row([campos_ponto["pausa_fim"], campos_ponto["saida"]],
                       spacing=8),
                campo_obs,
                ft.Row(
                    [
                        ft.OutlinedButton(
                            "Limpar dia",
                            icon=ft.Icons.DELETE_OUTLINE,
                            on_click=lambda e: limpar_dia(),
                            expand=True,
                        ),
                        ft.FilledButton(
                            "Salvar",
                            icon=ft.Icons.SAVE_ROUNDED,
                            on_click=lambda e: salvar_dia(),
                            expand=True,
                        ),
                    ],
                    spacing=8,
                ),
            ],
            spacing=10,
        ),
        visible=False,
    )

    def toggle_editor(_):
        editor_manual.visible = not editor_manual.visible
        btn_toggle_editor.icon = (ft.Icons.EXPAND_LESS_ROUNDED
                                  if editor_manual.visible
                                  else ft.Icons.EXPAND_MORE_ROUNDED)
        page.update()

    btn_toggle_editor = ft.TextButton(
        "Ajuste manual",
        icon=ft.Icons.EXPAND_MORE_ROUNDED,
        on_click=toggle_editor,
    )

    # -------- lógica hoje --------
    def registro_do_dia():
        reg = achar_registro(state["registros"], state["data_atual"])
        if reg:
            return reg
        return {
            "data": state["data_atual"],
            "entrada": "",
            "pausa_inicio": "",
            "pausa_fim": "",
            "saida": "",
            "observacao": "",
            "horas_contrato_override": "",
        }

    def _sub(txt):
        return txt if txt else "--:--"

    def sync_campos_do_dia():
        reg = registro_do_dia()
        for k, tf in campos_ponto.items():
            tf.value = reg.get(k, "") or ""
        campo_obs.value = reg.get("observacao", "") or ""
        lbl_data.value = data_por_extenso(state["data_atual"])
        lbl_data_sub.value = "Toque no calendário para trocar de data"

        c = calcular_registro(reg, state["config"])
        lbl_trab_dia.value = fmt_horas(c["horas_trab"])
        lbl_contrato_dia.value = fmt_horas(c["horas_contrato"])
        lbl_extras_dia.value = fmt_horas(c["horas_extras"])

        btn_entrada_sub.value = _sub(reg.get("entrada", ""))
        btn_pausa_sub.value = _sub(reg.get("pausa_inicio", ""))
        btn_volta_sub.value = _sub(reg.get("pausa_fim", ""))
        btn_saida_sub.value = _sub(reg.get("saida", ""))

        for lbl, val in [(btn_entrada_sub, reg.get("entrada")),
                         (btn_pausa_sub, reg.get("pausa_inicio")),
                         (btn_volta_sub, reg.get("pausa_fim")),
                         (btn_saida_sub, reg.get("saida"))]:
            lbl.color = CLR_TEXT if val else CLR_MUTED

        page.update()

    def escolher_data(_):
        def on_ok(ev):
            d = ev.control.value
            if d:
                state["data_atual"] = d.strftime("%Y-%m-%d")
                sync_campos_do_dia()
        dp = ft.DatePicker(
            first_date=datetime(2020, 1, 1),
            last_date=datetime(2100, 12, 31),
            value=datetime.strptime(state["data_atual"], "%Y-%m-%d"),
            on_change=on_ok,
        )
        page.open(dp)

    def bater(campo):
        try:
            _ = datetime.strptime(state["data_atual"], "%Y-%m-%d")
        except Exception:
            toast("Data inválida.", ok=False)
            return
        reg = registro_do_dia()
        reg[campo] = agora_hm()
        upsert_registro(state["registros"], reg)
        salvar_registros(page, state["registros"])
        sync_campos_do_dia()
        atualizar_lista_mes()
        rotulo = {"entrada": "Entrada", "pausa_inicio": "Pausa",
                  "pausa_fim": "Volta", "saida": "Saída"}[campo]
        toast(f"{rotulo} registrada às {reg[campo]}")

    def salvar_dia():
        reg = registro_do_dia()
        for k, tf in campos_ponto.items():
            v = (tf.value or "").strip()
            if v:
                try:
                    parse_hora(v)
                except ValueError as ex:
                    toast(str(ex), ok=False)
                    return
            reg[k] = v
        reg["observacao"] = (campo_obs.value or "").strip()
        upsert_registro(state["registros"], reg)
        salvar_registros(page, state["registros"])
        sync_campos_do_dia()
        atualizar_lista_mes()
        toast("Registro salvo.")

    def limpar_dia():
        reg = registro_do_dia()
        for k in ("entrada", "pausa_inicio", "pausa_fim", "saida", "observacao"):
            reg[k] = ""
        upsert_registro(state["registros"], reg)
        salvar_registros(page, state["registros"])
        sync_campos_do_dia()
        atualizar_lista_mes()
        toast("Registro limpo.")

    aba_hoje = ft.Container(
        content=ft.Column(
            [
                # Header data
                ft.Row(
                    [
                        ft.Column([lbl_data, lbl_data_sub], spacing=2,
                                  expand=True),
                        ft.IconButton(
                            ft.Icons.CALENDAR_MONTH_ROUNDED,
                            on_click=escolher_data,
                            tooltip="Trocar data",
                            icon_color=CLR_PRIMARY,
                        ),
                    ],
                ),
                # Card do totalizador
                card(
                    ft.Column(
                        [
                            ft.Column(
                                [lbl_trab_dia, lbl_trab_sub],
                                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                                spacing=0,
                            ),
                            ft.Divider(height=1, color=CLR_BORDER),
                            ft.Row(
                                [
                                    stat("Contrato", "", size_valor=16),
                                    stat("Extras", "", cor=CLR_EXTRA,
                                         size_valor=16),
                                ],
                                alignment=ft.MainAxisAlignment.SPACE_AROUND,
                            ),
                        ],
                        spacing=12,
                        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                    padding=20,
                ),
                # Grade 2x2 de botões
                ft.Row([btn_entrada_c, btn_pausa_c], spacing=10),
                ft.Row([btn_volta_c, btn_saida_c], spacing=10),
                # Editor manual (colapsável)
                btn_toggle_editor,
                editor_manual,
            ],
            spacing=14,
            scroll=ft.ScrollMode.AUTO,
        ),
        padding=16,
        expand=True,
    )

    # Substituir os labels vazios do card por labels ligados aos valores reais.
    # Refazer o card do totalizador com referências corretas:
    aba_hoje.content.controls[1] = card(
        ft.Column(
            [
                ft.Column(
                    [lbl_trab_dia, lbl_trab_sub],
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                    spacing=0,
                ),
                ft.Container(height=1, bgcolor=CLR_BORDER),
                ft.Row(
                    [
                        ft.Column(
                            [
                                ft.Text("Contrato", size=11, color=CLR_MUTED,
                                        weight=ft.FontWeight.W_500),
                                lbl_contrato_dia,
                            ],
                            spacing=2,
                            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                        ),
                        ft.Container(width=1, height=32, bgcolor=CLR_BORDER),
                        ft.Column(
                            [
                                ft.Text("Extras", size=11, color=CLR_MUTED,
                                        weight=ft.FontWeight.W_500),
                                lbl_extras_dia,
                            ],
                            spacing=2,
                            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                        ),
                    ],
                    alignment=ft.MainAxisAlignment.SPACE_AROUND,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                ),
            ],
            spacing=14,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        ),
        padding=20,
    )

    # ============================================================
    #                   ABA MÊS
    # ============================================================
    dd_mes = ft.Dropdown(label="Mês", border_color=CLR_BORDER, dense=True)
    lbl_metric_trab = ft.Text("00:00", size=20, weight=ft.FontWeight.BOLD,
                              color=CLR_TEXT)
    lbl_metric_contrato = ft.Text("00:00", size=20, weight=ft.FontWeight.BOLD,
                                  color=CLR_TEXT)
    lbl_metric_saldo = ft.Text("00:00", size=20, weight=ft.FontWeight.BOLD,
                               color=CLR_TEXT)
    lbl_metric_extras = ft.Text("00:00", size=20, weight=ft.FontWeight.BOLD,
                                color=CLR_EXTRA)
    lbl_metric_valor = ft.Text("", size=13, color=CLR_MUTED)

    lista_mes = ft.ListView(expand=True, spacing=8, padding=0)

    def meses_existentes():
        meses = sorted({r["data"][:7] for r in state["registros"] if r.get("data")})
        atual = date.today().strftime("%Y-%m")
        if atual not in meses:
            meses.append(atual)
            meses.sort()
        return meses

    def preencher_dropdown_meses():
        meses = meses_existentes()
        dd_mes.options = [ft.dropdown.Option(m) for m in meses]
        if state["mes_atual"] not in meses:
            state["mes_atual"] = meses[-1]
        dd_mes.value = state["mes_atual"]

    def registros_do_mes():
        return [r for r in state["registros"]
                if r.get("data", "").startswith(state["mes_atual"])]

    def carregar_data_no_editor(data_iso):
        state["data_atual"] = data_iso
        sync_campos_do_dia()
        selecionar_aba(0)

    def _card_metrica(label, valor_widget, sub_widget=None):
        col = [
            ft.Text(label, size=11, color=CLR_MUTED,
                    weight=ft.FontWeight.W_500),
            valor_widget,
        ]
        if sub_widget:
            col.append(sub_widget)
        return card(
            ft.Column(col, spacing=2), padding=14, bg=CLR_SURFACE_2,
        )

    def atualizar_lista_mes():
        preencher_dropdown_meses()
        regs = sorted(registros_do_mes(), key=lambda r: r.get("data", ""))
        lista_mes.controls.clear()

        for r in regs:
            c = calcular_registro(r, state["config"])
            try:
                d = datetime.strptime(r["data"], "%Y-%m-%d").date()
                dia_lbl = DIAS_SEMANA_CURTO[d.weekday()]
                data_lbl = d.strftime("%d/%m")
            except Exception:
                dia_lbl = ""
                data_lbl = r.get("data", "")

            saldo_dia = c["horas_trab"] - c["horas_contrato"]
            if c["horas_extras"] > 0:
                cor_lateral = CLR_EXTRA
            elif saldo_dia < 0 and c["horas_trab"] > 0:
                cor_lateral = CLR_SAIDA
            else:
                cor_lateral = CLR_BORDER

            entrada_txt = r.get("entrada") or "--:--"
            saida_txt = r.get("saida") or "--:--"
            pausa_txt = ""
            if r.get("pausa_inicio") or r.get("pausa_fim"):
                pausa_txt = (f"Pausa {r.get('pausa_inicio') or '--:--'}"
                             f"→{r.get('pausa_fim') or '--:--'}")

            linha = ft.Container(
                content=ft.Row(
                    [
                        ft.Container(width=4, bgcolor=cor_lateral,
                                     border_radius=4),
                        ft.Column(
                            [
                                ft.Text(data_lbl,
                                        weight=ft.FontWeight.BOLD,
                                        color=CLR_TEXT),
                                ft.Text(dia_lbl, size=11, color=CLR_MUTED),
                            ],
                            spacing=0,
                            width=44,
                        ),
                        ft.Column(
                            [
                                ft.Text(f"{entrada_txt}  →  {saida_txt}",
                                        size=13, color=CLR_TEXT,
                                        weight=ft.FontWeight.W_500),
                                ft.Text(pausa_txt, size=11, color=CLR_MUTED),
                            ],
                            spacing=2,
                            expand=True,
                        ),
                        ft.Column(
                            [
                                ft.Text(fmt_horas(c["horas_trab"]),
                                        weight=ft.FontWeight.BOLD,
                                        color=CLR_TEXT),
                                ft.Text(
                                    (f"+{fmt_horas(c['horas_extras'])}"
                                     if c["horas_extras"] > 0
                                     else fmt_horas(saldo_dia)),
                                    size=11,
                                    color=(CLR_EXTRA if c["horas_extras"] > 0
                                           else (CLR_SAIDA if saldo_dia < 0
                                                 else CLR_MUTED)),
                                ),
                            ],
                            spacing=2,
                            horizontal_alignment=ft.CrossAxisAlignment.END,
                        ),
                    ],
                    spacing=10,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                ),
                padding=12,
                border_radius=12,
                bgcolor=CLR_SURFACE,
                border=borda(),
                on_click=lambda e, iso=r["data"]: carregar_data_no_editor(iso),
                ink=True,
            )
            lista_mes.controls.append(linha)

        if not lista_mes.controls:
            lista_mes.controls.append(
                ft.Container(
                    content=ft.Column(
                        [
                            ft.Icon(ft.Icons.EVENT_BUSY, size=48,
                                    color=CLR_MUTED),
                            ft.Text("Nenhum registro neste mês",
                                    color=CLR_MUTED),
                        ],
                        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                        spacing=8,
                    ),
                    padding=40,
                    alignment=ft.alignment.center,
                )
            )

        res = resumo_periodo(regs, state["config"])
        vh = float(state["config"].get("valor_hora", 0.0) or 0.0)
        mult = float(state["config"].get("multiplicador_extra", 1.5) or 1.5)
        valor_extras = res["extras"] * vh * mult

        lbl_metric_trab.value = fmt_horas(res["trab"])
        lbl_metric_contrato.value = fmt_horas(res["contrato"])
        lbl_metric_saldo.value = fmt_horas(res["saldo"])
        lbl_metric_saldo.color = (CLR_EXTRA if res["saldo"] > 0
                                  else CLR_SAIDA if res["saldo"] < 0
                                  else CLR_TEXT)
        lbl_metric_extras.value = fmt_horas(res["extras"])
        if vh > 0:
            lbl_metric_valor.value = f"R$ {valor_extras:,.2f}"
        else:
            lbl_metric_valor.value = "defina R$/h em Ajustes"

        page.update()

    dd_mes.on_change = lambda e: (state.__setitem__("mes_atual", dd_mes.value)
                                  or atualizar_lista_mes())

    aba_mes = ft.Container(
        content=ft.Column(
            [
                ft.Row(
                    [
                        ft.Container(content=dd_mes, expand=True),
                        ft.IconButton(
                            ft.Icons.REFRESH_ROUNDED,
                            on_click=lambda e: atualizar_lista_mes(),
                            icon_color=CLR_PRIMARY,
                        ),
                    ],
                    spacing=8,
                ),
                # Grade de métricas 2x2
                ft.Row(
                    [
                        _card_metrica("Trabalhado", lbl_metric_trab),
                        _card_metrica("Contratual", lbl_metric_contrato),
                    ],
                    spacing=8,
                ),
                ft.Row(
                    [
                        _card_metrica("Saldo", lbl_metric_saldo),
                        _card_metrica("Extras", lbl_metric_extras,
                                      lbl_metric_valor),
                    ],
                    spacing=8,
                ),
                ft.Text("Dias do mês", size=13,
                        color=CLR_MUTED,
                        weight=ft.FontWeight.W_500),
                lista_mes,
            ],
            spacing=12,
            expand=True,
        ),
        padding=16,
        expand=True,
    )

    # Aplicar expand nas colunas de métrica
    for row in (aba_mes.content.controls[1], aba_mes.content.controls[2]):
        for c in row.controls:
            c.expand = True

    # ============================================================
    #                   ABA AJUSTES
    # ============================================================
    tf_horas_dia = ft.TextField(label="Horas contratuais / dia",
                                border_color=CLR_BORDER,
                                keyboard_type=ft.KeyboardType.NUMBER)
    tf_valor_hora = ft.TextField(label="Valor por hora (R$)",
                                 border_color=CLR_BORDER,
                                 keyboard_type=ft.KeyboardType.NUMBER)
    tf_mult = ft.TextField(label="Multiplicador hora extra",
                           border_color=CLR_BORDER,
                           keyboard_type=ft.KeyboardType.NUMBER)
    chks_dias = [ft.Checkbox(label=nm, fill_color=CLR_PRIMARY)
                 for nm in DIAS_SEMANA_CURTO]

    def sync_form_config():
        cfg = state["config"]
        tf_horas_dia.value = str(cfg.get("horas_contratuais_dia", 8.0))
        tf_valor_hora.value = str(cfg.get("valor_hora", 0.0))
        tf_mult.value = str(cfg.get("multiplicador_extra", 1.5))
        for i, chk in enumerate(chks_dias):
            chk.value = i in cfg.get("dias_uteis", [])
        page.update()

    def salvar_cfg(_):
        try:
            state["config"]["horas_contratuais_dia"] = float(tf_horas_dia.value or 0)
            state["config"]["valor_hora"] = float(tf_valor_hora.value or 0)
            state["config"]["multiplicador_extra"] = float(tf_mult.value or 1.5)
            state["config"]["dias_uteis"] = [i for i, c in enumerate(chks_dias) if c.value]
        except ValueError:
            toast("Valores inválidos.", ok=False)
            return
        salvar_config(page, state["config"])
        atualizar_lista_mes()
        sync_campos_do_dia()
        toast("Configuração salva.")

    def exportar(_):
        if not state["registros"]:
            toast("Nada para exportar.", ok=False)
            return
        dados = []
        for r in state["registros"]:
            c = calcular_registro(r, state["config"])
            dados.append({
                "data": r.get("data", ""),
                "entrada": r.get("entrada", ""),
                "pausa_inicio": r.get("pausa_inicio", ""),
                "pausa_fim": r.get("pausa_fim", ""),
                "saida": r.get("saida", ""),
                "observacao": r.get("observacao", ""),
                "horas_trabalhadas": fmt_horas(c["horas_trab"]),
                "horas_contrato": fmt_horas(c["horas_contrato"]),
                "horas_extras": fmt_horas(c["horas_extras"]),
                "horas_trab_dec": round(c["horas_trab"], 2),
                "horas_extras_dec": round(c["horas_extras"], 2),
            })
        por_mes = {}
        for r in state["registros"]:
            mes = r.get("data", "")[:7]
            if not mes:
                continue
            c = calcular_registro(r, state["config"])
            acc = por_mes.setdefault(mes, {"trab": 0.0, "contrato": 0.0,
                                           "extras": 0.0})
            acc["trab"] += c["horas_trab"]
            acc["contrato"] += c["horas_contrato"]
            acc["extras"] += c["horas_extras"]
        vh = float(state["config"].get("valor_hora", 0.0) or 0.0)
        mult = float(state["config"].get("multiplicador_extra", 1.5) or 1.5)
        resumo = []
        for mes, acc in sorted(por_mes.items()):
            resumo.append({
                "mes": mes,
                "trabalhado": fmt_horas(acc["trab"]),
                "contrato": fmt_horas(acc["contrato"]),
                "saldo": fmt_horas(acc["trab"] - acc["contrato"]),
                "extras": fmt_horas(acc["extras"]),
                "valor_extras_R$": round(acc["extras"] * vh * mult, 2),
            })

        payload = {
            "registros": dados,
            "resumo_mensal": resumo,
            "config": state["config"],
            "gerado_em": datetime.now().isoformat(timespec="seconds"),
        }

        # JSON
        pasta = diretorio_export()
        nome = f"horarios_{date.today().strftime('%Y%m%d_%H%M%S')}"
        json_path = pasta / f"{nome}.json"
        csv_path = pasta / f"{nome}.csv"
        try:
            with open(json_path, "w", encoding="utf-8") as f:
                json.dump(payload, f, indent=2, ensure_ascii=False)
            import csv
            if dados:
                with open(csv_path, "w", newline="", encoding="utf-8") as f:
                    w = csv.DictWriter(f, fieldnames=list(dados[0].keys()))
                    w.writeheader()
                    w.writerows(dados)
            toast(f"Salvo em: {json_path}")
        except Exception as ex:
            toast(f"Falha ao exportar: {ex}", ok=False)

    def apagar_tudo(_):
        dlg = ft.AlertDialog(modal=True)

        def confirmar(sim):
            if sim:
                state["registros"] = []
                salvar_registros(page, [])
                atualizar_lista_mes()
                sync_campos_do_dia()
                toast("Todos os registros foram apagados.")
            page.close(dlg)

        dlg.title = ft.Text("Apagar tudo?")
        dlg.content = ft.Text("Isso remove todos os registros salvos "
                              "no aparelho.")
        dlg.actions = [
            ft.TextButton("Cancelar", on_click=lambda e: confirmar(False)),
            ft.FilledButton(
                "Apagar",
                icon=ft.Icons.DELETE_FOREVER_ROUNDED,
                on_click=lambda e: confirmar(True),
                style=ft.ButtonStyle(bgcolor=CLR_SAIDA, color="#FFFFFF"),
            ),
        ]
        page.open(dlg)

    aba_config = ft.Container(
        content=ft.Column(
            [
                card(
                    ft.Column(
                        [
                            secao_titulo(ft.Icons.WORK_HISTORY_ROUNDED,
                                         "Jornada"),
                            tf_horas_dia,
                            ft.Text("Dias úteis", size=12, color=CLR_MUTED),
                            ft.Row(chks_dias, wrap=True, spacing=4),
                        ],
                        spacing=10,
                    ),
                ),
                card(
                    ft.Column(
                        [
                            secao_titulo(ft.Icons.PAYMENTS_ROUNDED,
                                         "Hora extra"),
                            tf_valor_hora,
                            tf_mult,
                        ],
                        spacing=10,
                    ),
                ),
                ft.FilledButton(
                    "Salvar configuração",
                    icon=ft.Icons.SAVE_ROUNDED,
                    on_click=salvar_cfg,
                    height=48,
                ),
                card(
                    ft.Column(
                        [
                            secao_titulo(ft.Icons.STORAGE_ROUNDED, "Dados"),
                            ft.Text(
                                "Exporta um JSON e um CSV com todos os "
                                "registros e o resumo mensal.",
                                size=12, color=CLR_MUTED,
                            ),
                            ft.FilledTonalButton(
                                "Exportar registros",
                                icon=ft.Icons.FILE_DOWNLOAD_ROUNDED,
                                on_click=exportar,
                            ),
                            ft.OutlinedButton(
                                "Apagar tudo",
                                icon=ft.Icons.DELETE_FOREVER_ROUNDED,
                                on_click=apagar_tudo,
                                style=ft.ButtonStyle(color=CLR_SAIDA),
                            ),
                        ],
                        spacing=10,
                    ),
                ),
            ],
            spacing=14,
            scroll=ft.ScrollMode.AUTO,
        ),
        padding=16,
        expand=True,
    )

    # ============================================================
    #                   Layout final + NavigationBar
    # ============================================================
    abas = [aba_hoje, aba_mes, aba_config]
    body = ft.Container(content=abas[0], expand=True, bgcolor=CLR_BG)

    def selecionar_aba(i):
        body.content = abas[i]
        page.navigation_bar.selected_index = i
        page.update()

    page.navigation_bar = ft.NavigationBar(
        selected_index=0,
        bgcolor=CLR_SURFACE,
        indicator_color=CLR_PRIMARY + "33",
        destinations=[
            ft.NavigationBarDestination(icon=ft.Icons.TODAY_ROUNDED,
                                        label="Hoje"),
            ft.NavigationBarDestination(icon=ft.Icons.CALENDAR_MONTH_ROUNDED,
                                        label="Mês"),
            ft.NavigationBarDestination(icon=ft.Icons.SETTINGS_ROUNDED,
                                        label="Ajustes"),
        ],
        on_change=lambda e: selecionar_aba(e.control.selected_index),
    )

    page.add(body)

    # Inicialização
    sync_form_config()
    sync_campos_do_dia()
    atualizar_lista_mes()


if __name__ == "__main__":
    ft.run(main)
