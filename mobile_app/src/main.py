"""
Horários PJ — app mobile (Flet 0.80+).
Rodar em desktop:  flet run src/main.py
Gerar APK Android: flet build apk  (dentro de mobile_app/)
"""

import csv
import io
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


DIAS_SEMANA_CURTO = ["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"]
DIAS_SEMANA_LONGO = [
    "Segunda", "Terça", "Quarta", "Quinta", "Sexta", "Sábado", "Domingo"
]

CAMPOS_HORA = ["entrada", "pausa_inicio", "pausa_fim", "saida"]

# Paleta
CLR_BG = "#0F1420"
CLR_SURFACE = "#171C2A"
CLR_SURFACE_2 = "#1F2637"
CLR_BORDER = "#2A3145"
CLR_TEXT = "#E7EAF2"
CLR_MUTED = "#8B92A8"
CLR_PRIMARY = "#6C8DFF"
CLR_ENTRADA = "#22C55E"
CLR_PAUSA = "#F59E0B"
CLR_VOLTA = "#3B82F6"
CLR_SAIDA = "#EF4444"
CLR_EXTRA = "#10B981"


# ---------------------- Persistência (arquivo JSON) ----------------------

def _storage_dir() -> Path:
    for env in ("FLET_APP_STORAGE_DATA", "APPDATA", "XDG_DATA_HOME"):
        v = os.environ.get(env)
        if v:
            p = Path(v) / "horarios_pj"
            try:
                p.mkdir(parents=True, exist_ok=True)
                return p
            except Exception:
                continue
    p = Path.home() / ".horarios_pj"
    try:
        p.mkdir(parents=True, exist_ok=True)
        return p
    except Exception:
        return Path.cwd()


def _load_json(path: Path, default):
    if path.exists():
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return default


def _save_json(path: Path, data):
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
    except Exception:
        pass


def carregar_registros(_page):
    return _load_json(_storage_dir() / "registros.json", [])


def salvar_registros(_page, registros):
    _save_json(_storage_dir() / "registros.json", registros)


def carregar_config(_page):
    cfg = json.loads(json.dumps(CONFIG_PADRAO))  # deep copy
    stored = _load_json(_storage_dir() / "config.json", {})
    cfg.update(stored)
    hp = dict(CONFIG_PADRAO["horarios_padrao"])
    hp.update(cfg.get("horarios_padrao", {}))
    cfg["horarios_padrao"] = hp
    return cfg


def salvar_config(_page, cfg):
    _save_json(_storage_dir() / "config.json", cfg)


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


CAMPOS_TEMPLATE = ["data", "entrada", "pausa_inicio", "pausa_fim", "saida",
                   "observacao"]

TEMPLATE_REGISTROS = [
    {"data": "2026-08-24", "entrada": "07:45", "pausa_inicio": "11:00",
     "pausa_fim": "12:30", "saida": "17:30", "observacao": ""},
    {"data": "2026-08-25", "entrada": "07:50", "pausa_inicio": "11:00",
     "pausa_fim": "12:30", "saida": "18:15",
     "observacao": "Reunião fora do horário"},
    {"data": "2026-08-26", "entrada": "07:45", "pausa_inicio": "11:00",
     "pausa_fim": "12:30", "saida": "17:30", "observacao": ""},
]


def pasta_documentos() -> Path:
    """Retorna a melhor pasta para trocar arquivos com o usuário."""
    home = Path.home()
    for cand in [home / "Documents", home / "Documentos"]:
        if cand.exists():
            return cand
    # fallback: usa o dir de storage do app
    return _storage_dir()


def gerar_template_json() -> str:
    return json.dumps({"registros": TEMPLATE_REGISTROS},
                      indent=2, ensure_ascii=False)


def gerar_template_csv() -> str:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=CAMPOS_TEMPLATE)
    w.writeheader()
    for r in TEMPLATE_REGISTROS:
        w.writerow({k: r.get(k, "") for k in CAMPOS_TEMPLATE})
    return buf.getvalue()


def parse_importacao(texto: str) -> list:
    """Recebe JSON ou CSV como texto e devolve lista de registros
    validados. Levanta ValueError com mensagem legível se algo estiver
    errado."""
    from horarios_core import parse_hora  # local para permitir import em teste

    texto = (texto or "").strip()
    if not texto:
        raise ValueError("Conteúdo vazio.")

    if texto[0] in "{[":
        try:
            data = json.loads(texto)
        except json.JSONDecodeError as ex:
            raise ValueError(f"JSON inválido: {ex.msg}")
        if isinstance(data, dict) and "registros" in data:
            bruto = data["registros"]
        elif isinstance(data, list):
            bruto = data
        else:
            raise ValueError(
                "JSON precisa ser lista de registros ou objeto com 'registros'."
            )
        if not isinstance(bruto, list):
            raise ValueError(
                "'registros' precisa ser uma lista de objetos."
            )
    else:
        try:
            reader = csv.DictReader(io.StringIO(texto))
            bruto = list(reader)
        except Exception as ex:
            raise ValueError(f"CSV inválido: {ex}")
        if not bruto:
            raise ValueError("Nenhum registro encontrado no CSV.")

    saida = []
    for i, r in enumerate(bruto, 1):
        if not isinstance(r, dict):
            raise ValueError(f"Linha {i}: formato inesperado.")
        data_str = str(r.get("data") or "").strip()
        if not data_str:
            raise ValueError(f"Linha {i}: campo 'data' obrigatório.")
        try:
            datetime.strptime(data_str, "%Y-%m-%d")
        except ValueError:
            raise ValueError(
                f"Linha {i}: data '{data_str}' inválida (use AAAA-MM-DD)."
            )
        novo = {"data": data_str}
        for k in ("entrada", "pausa_inicio", "pausa_fim", "saida"):
            v = str(r.get(k) or "").strip()
            if v:
                try:
                    parse_hora(v)
                except ValueError:
                    raise ValueError(
                        f"Linha {i} ({data_str}): {k} '{v}' inválido "
                        "(use HH:MM)."
                    )
            novo[k] = v
        novo["observacao"] = str(r.get("observacao") or "").strip()
        novo["horas_contrato_override"] = str(
            r.get("horas_contrato_override") or ""
        ).strip()
        saida.append(novo)
    return saida


def aplicar_importacao(registros_existentes, novos, substituir=False):
    """Mescla (por data, novos vencem) ou substitui a lista inteira.
    Retorna a nova lista ordenada."""
    if substituir:
        base = []
    else:
        base = list(registros_existentes)
    for n in novos:
        upsert_registro(base, n)
    base.sort(key=lambda r: r.get("data", ""))
    return base


# ---------------------- Componentes visuais ----------------------

def borda(w=1, c=CLR_BORDER):
    side = ft.BorderSide(w, c)
    return ft.Border(top=side, right=side, bottom=side, left=side)


def card(content, padding=16, bg=CLR_SURFACE):
    return ft.Container(
        content=content, padding=padding, border_radius=16,
        bgcolor=bg, border=borda(),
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
    page.theme = ft.Theme(color_scheme_seed=CLR_PRIMARY, use_material3=True)

    state = {
        "registros": carregar_registros(page),
        "config": carregar_config(page),
        "data_atual": hoje_iso(),
        "mes_atual": hoje_iso()[:7],
    }

    # ---- Compat helpers p/ Flet 0.80 (page.open não existe) ----
    def _abrir(ctrl):
        """Abre SnackBar / Dialog / Picker de forma compatível."""
        m = getattr(page, "open", None)
        if callable(m):
            try:
                m(ctrl)
                return
            except Exception:
                pass
        try:
            if ctrl not in page.overlay:
                page.overlay.append(ctrl)
        except Exception:
            page.overlay.append(ctrl)
        try:
            ctrl.open = True
        except Exception:
            pass
        page.update()

    def _fechar(ctrl):
        m = getattr(page, "close", None)
        if callable(m):
            try:
                m(ctrl)
                return
            except Exception:
                pass
        try:
            ctrl.open = False
        except Exception:
            pass
        page.update()

    def toast(msg, ok=True):
        cor = CLR_EXTRA if ok else CLR_SAIDA
        _abrir(ft.SnackBar(
            content=ft.Text(msg, color="#0B0F19", weight=ft.FontWeight.BOLD),
            bgcolor=cor,
            behavior=ft.SnackBarBehavior.FLOATING,
        ))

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

    # ============================================================
    #                   ABA HOJE
    # ============================================================
    lbl_data = ft.Text(size=15, weight=ft.FontWeight.W_600, color=CLR_TEXT)
    lbl_data_sub = ft.Text(size=11, color=CLR_MUTED)

    lbl_trab_dia = ft.Text("00:00", size=48, weight=ft.FontWeight.BOLD,
                           color=CLR_TEXT)
    lbl_trab_sub = ft.Text("Trabalhado hoje", size=12, color=CLR_MUTED)
    lbl_contrato_dia = ft.Text("00:00", size=16, weight=ft.FontWeight.BOLD,
                               color=CLR_TEXT)
    lbl_extras_dia = ft.Text("00:00", size=16, weight=ft.FontWeight.BOLD,
                             color=CLR_EXTRA)

    campo_obs = ft.TextField(
        label="Observação", multiline=True, min_lines=1, max_lines=3,
        border_color=CLR_BORDER,
        on_change=lambda e: alterar_obs(e.control.value),
    )

    # ------------- botões-cartão de ponto -------------
    time_lbls = {}     # campo -> Text (mostrando o horário atual)
    time_hints = {}    # campo -> Text (mostrando o padrão em cinza)

    def _cor_por_campo(campo):
        return {
            "entrada": CLR_ENTRADA, "pausa_inicio": CLR_PAUSA,
            "pausa_fim": CLR_VOLTA, "saida": CLR_SAIDA,
        }[campo]

    def _icone_por_campo(campo):
        return {
            "entrada": ft.Icons.LOGIN_ROUNDED,
            "pausa_inicio": ft.Icons.PAUSE_CIRCLE_ROUNDED,
            "pausa_fim": ft.Icons.PLAY_CIRCLE_ROUNDED,
            "saida": ft.Icons.LOGOUT_ROUNDED,
        }[campo]

    def _label_por_campo(campo):
        return {
            "entrada": "Entrada", "pausa_inicio": "Pausa",
            "pausa_fim": "Volta", "saida": "Saída",
        }[campo]

    def bater(campo):
        hora = agora_hm()
        _alterar_valor(campo, hora)
        toast(f"{_label_por_campo(campo)} registrada às {hora}")

    def alterar_obs(valor):
        reg = registro_do_dia()
        reg["observacao"] = (valor or "").strip()
        upsert_registro(state["registros"], reg)
        salvar_registros(page, state["registros"])
        _sync_dashboard_dia()

    def _alterar_valor(campo, valor, mostrar_toast=False):
        valor = (valor or "").strip()
        if valor:
            try:
                parse_hora(valor)
            except ValueError as ex:
                toast(str(ex), ok=False)
                return False
        reg = registro_do_dia()
        reg[campo] = valor
        upsert_registro(state["registros"], reg)
        salvar_registros(page, state["registros"])
        _sync_dashboard_dia()
        atualizar_lista_mes()
        if mostrar_toast:
            toast(f"{_label_por_campo(campo)}: {valor or '(vazio)'}")
        return True

    def editar_manual(campo):
        """Modal para editar/limpar o horário manualmente."""
        atual = registro_do_dia().get(campo, "") or ""
        padrao = state["config"]["horarios_padrao"].get(campo, "")
        tf = ft.TextField(
            value=atual,
            hint_text=padrao or "HH:MM",
            border_color=CLR_BORDER,
            keyboard_type=ft.KeyboardType.DATETIME,
            autofocus=True,
        )
        dlg = ft.AlertDialog(modal=True)

        def ok(_):
            if _alterar_valor(campo, tf.value, mostrar_toast=True):
                _fechar(dlg)

        def limpar(_):
            _alterar_valor(campo, "", mostrar_toast=True)
            _fechar(dlg)

        dlg.title = ft.Text(f"Editar {_label_por_campo(campo)}")
        dlg.content = ft.Container(content=tf, width=280)
        dlg.actions = [
            ft.TextButton("Cancelar", on_click=lambda e: _fechar(dlg)),
            ft.TextButton("Limpar", on_click=limpar,
                          style=ft.ButtonStyle(color=CLR_SAIDA)),
            ft.FilledButton("Salvar", on_click=ok),
        ]
        _abrir(dlg)

    def cartao_ponto(campo):
        cor = _cor_por_campo(campo)
        icon = _icone_por_campo(campo)
        rotulo = _label_por_campo(campo)
        padrao = state["config"]["horarios_padrao"].get(campo, "--:--")

        lbl = ft.Text("--:--", size=28, weight=ft.FontWeight.BOLD,
                      color=CLR_MUTED, text_align=ft.TextAlign.CENTER,
                      no_wrap=True)
        hint = ft.Text(f"padrão {padrao}", size=10, color=CLR_MUTED,
                       text_align=ft.TextAlign.CENTER, no_wrap=True)
        time_lbls[campo] = lbl
        time_hints[campo] = hint

        header = ft.Row(
            [
                ft.Icon(icon, size=14, color=cor),
                ft.Text(rotulo, size=12, color=CLR_MUTED,
                        weight=ft.FontWeight.W_600, no_wrap=True,
                        expand=True),
                ft.Container(
                    content=ft.Icon(ft.Icons.PLAY_ARROW_ROUNDED,
                                    color="#FFFFFF", size=18),
                    width=32, height=32,
                    border_radius=999,
                    bgcolor=cor,
                    alignment=ft.Alignment.CENTER,
                ),
            ],
            spacing=6,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )

        return ft.Container(
            content=ft.Column(
                [
                    header,
                    ft.Container(height=6),
                    lbl,
                    hint,
                ],
                spacing=0,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                tight=True,
            ),
            padding=12,
            border_radius=14,
            bgcolor=CLR_SURFACE_2,
            border=borda(),
            on_click=lambda e: bater(campo),
            on_long_press=lambda e: editar_manual(campo),
            ink=True,
            expand=True,
            tooltip="Toque para bater · segure para editar",
        )

    cartao_entrada = cartao_ponto("entrada")
    cartao_pausa = cartao_ponto("pausa_inicio")
    cartao_volta = cartao_ponto("pausa_fim")
    cartao_saida = cartao_ponto("saida")
    for c in (cartao_entrada, cartao_pausa, cartao_volta, cartao_saida):
        c.expand = True

    # -------- lógica dashboard --------
    def _sync_dashboard_dia():
        reg = registro_do_dia()
        c = calcular_registro(reg, state["config"])
        lbl_trab_dia.value = fmt_horas(c["horas_trab"])
        lbl_contrato_dia.value = fmt_horas(c["horas_contrato"])
        lbl_extras_dia.value = fmt_horas(c["horas_extras"])
        lbl_data.value = data_por_extenso(state["data_atual"])
        lbl_data_sub.value = "Toque no calendário para trocar de data"
        for k, lbl in time_lbls.items():
            valor = reg.get(k, "") or ""
            lbl.value = valor if valor else "--:--"
            lbl.color = CLR_TEXT if valor else CLR_MUTED
            padrao = state["config"]["horarios_padrao"].get(k, "")
            time_hints[k].value = f"padrão {padrao}" if padrao else ""
        campo_obs.value = reg.get("observacao", "") or ""
        page.update()

    def escolher_data(_):
        def on_ok(ev):
            d = ev.control.value
            if d:
                state["data_atual"] = d.strftime("%Y-%m-%d")
                _sync_dashboard_dia()
        dp = ft.DatePicker(
            first_date=datetime(2020, 1, 1),
            last_date=datetime(2100, 12, 31),
            value=datetime.strptime(state["data_atual"], "%Y-%m-%d"),
            on_change=on_ok,
        )
        _abrir(dp)

    def preencher_padrao(_):
        cfg = state["config"]["horarios_padrao"]
        reg = registro_do_dia()
        for campo in CAMPOS_HORA:
            reg[campo] = cfg.get(campo, "")
        upsert_registro(state["registros"], reg)
        salvar_registros(page, state["registros"])
        _sync_dashboard_dia()
        atualizar_lista_mes()
        toast("Dia preenchido com o horário padrão.")

    def limpar_dia(_):
        reg = registro_do_dia()
        for k in CAMPOS_HORA + ["observacao"]:
            reg[k] = ""
        upsert_registro(state["registros"], reg)
        salvar_registros(page, state["registros"])
        _sync_dashboard_dia()
        atualizar_lista_mes()
        toast("Dia limpo.")

    card_totalizador = card(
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

    aba_hoje = ft.Container(
        content=ft.Column(
            [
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
                card_totalizador,
                ft.Row([cartao_entrada, cartao_pausa], spacing=10),
                ft.Row([cartao_volta, cartao_saida], spacing=10),
                ft.Row(
                    [
                        ft.OutlinedButton(
                            "Preencher padrão",
                            icon=ft.Icons.AUTO_FIX_HIGH_ROUNDED,
                            on_click=preencher_padrao,
                            expand=True,
                        ),
                        ft.OutlinedButton(
                            "Limpar dia",
                            icon=ft.Icons.DELETE_OUTLINE_ROUNDED,
                            on_click=limpar_dia,
                            expand=True,
                        ),
                    ],
                    spacing=8,
                ),
                campo_obs,
            ],
            spacing=14,
            scroll=ft.ScrollMode.AUTO,
        ),
        padding=16,
        expand=True,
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
        _sync_dashboard_dia()
        selecionar_aba(0)

    def _card_metrica(label, valor_widget, sub_widget=None):
        col = [
            ft.Text(label, size=11, color=CLR_MUTED,
                    weight=ft.FontWeight.W_500),
            valor_widget,
        ]
        if sub_widget:
            col.append(sub_widget)
        return card(ft.Column(col, spacing=2), padding=14, bg=CLR_SURFACE_2)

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
                    alignment=ft.Alignment.CENTER,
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
        lbl_metric_valor.value = (f"R$ {valor_extras:,.2f}" if vh > 0
                                  else "defina R$/h em Ajustes")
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
                ft.Text("Dias do mês", size=13, color=CLR_MUTED,
                        weight=ft.FontWeight.W_500),
                lista_mes,
            ],
            spacing=12,
            expand=True,
        ),
        padding=16,
        expand=True,
    )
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

    tf_padrao_entrada = ft.TextField(label="Entrada", border_color=CLR_BORDER,
                                     hint_text="HH:MM", expand=True)
    tf_padrao_pausa_i = ft.TextField(label="Pausa início",
                                     border_color=CLR_BORDER,
                                     hint_text="HH:MM", expand=True)
    tf_padrao_pausa_f = ft.TextField(label="Volta", border_color=CLR_BORDER,
                                     hint_text="HH:MM", expand=True)
    tf_padrao_saida = ft.TextField(label="Saída", border_color=CLR_BORDER,
                                   hint_text="HH:MM", expand=True)

    def sync_form_config():
        cfg = state["config"]
        tf_horas_dia.value = str(cfg.get("horas_contratuais_dia", 8.0))
        tf_valor_hora.value = str(cfg.get("valor_hora", 0.0))
        tf_mult.value = str(cfg.get("multiplicador_extra", 1.5))
        for i, chk in enumerate(chks_dias):
            chk.value = i in cfg.get("dias_uteis", [])
        hp = cfg.get("horarios_padrao", {})
        tf_padrao_entrada.value = hp.get("entrada", "")
        tf_padrao_pausa_i.value = hp.get("pausa_inicio", "")
        tf_padrao_pausa_f.value = hp.get("pausa_fim", "")
        tf_padrao_saida.value = hp.get("saida", "")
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
        for tf, chave in [(tf_padrao_entrada, "entrada"),
                          (tf_padrao_pausa_i, "pausa_inicio"),
                          (tf_padrao_pausa_f, "pausa_fim"),
                          (tf_padrao_saida, "saida")]:
            v = (tf.value or "").strip()
            if v:
                try:
                    parse_hora(v)
                except ValueError as ex:
                    toast(f"{chave}: {ex}", ok=False)
                    return
            state["config"]["horarios_padrao"][chave] = v
        salvar_config(page, state["config"])
        atualizar_lista_mes()
        _sync_dashboard_dia()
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

        pasta = _storage_dir()
        for cand in [Path.home() / "Documents", Path.home() / "Documentos"]:
            if cand.exists():
                pasta = cand
                break
        nome = f"horarios_{date.today().strftime('%Y%m%d_%H%M%S')}"
        json_path = pasta / f"{nome}.json"
        csv_path = pasta / f"{nome}.csv"
        try:
            with open(json_path, "w", encoding="utf-8") as f:
                json.dump(payload, f, indent=2, ensure_ascii=False)
            if dados:
                with open(csv_path, "w", newline="", encoding="utf-8") as f:
                    w = csv.DictWriter(f, fieldnames=list(dados[0].keys()))
                    w.writeheader()
                    w.writerows(dados)
            toast(f"Salvo em: {json_path}")
        except Exception as ex:
            toast(f"Falha ao exportar: {ex}", ok=False)

    def baixar_template(_):
        pasta = pasta_documentos()
        try:
            (pasta / "horarios_template.json").write_text(
                gerar_template_json(), encoding="utf-8")
            (pasta / "horarios_template.csv").write_text(
                gerar_template_csv(), encoding="utf-8")
            toast(f"Template salvo em: {pasta}")
        except Exception as ex:
            toast(f"Falha ao salvar template: {ex}", ok=False)

    def importar(_):
        input_tf = ft.TextField(
            hint_text="Cole aqui o JSON ou CSV…",
            multiline=True, min_lines=6, max_lines=12,
            border_color=CLR_BORDER,
        )
        chk_substituir = ft.Checkbox(
            label="Substituir todos os registros existentes",
            value=False, fill_color=CLR_PRIMARY,
        )
        status = ft.Text("", size=12, color=CLR_MUTED)
        dlg = ft.AlertDialog(modal=True)

        def carregar_arquivo(_):
            pasta = pasta_documentos()
            for nome in ("horarios_import.json", "horarios_import.csv",
                         "horarios_template.json"):
                p = pasta / nome
                if p.exists():
                    try:
                        input_tf.value = p.read_text(encoding="utf-8")
                        status.value = f"Carregado: {p}"
                        status.color = CLR_EXTRA
                        page.update()
                    except Exception as ex:
                        status.value = f"Erro lendo {p}: {ex}"
                        status.color = CLR_SAIDA
                        page.update()
                    return
            status.value = (f"Coloque um horarios_import.json ou .csv "
                            f"em {pasta}")
            status.color = CLR_SAIDA
            page.update()

        def confirmar(_):
            try:
                novos = parse_importacao(input_tf.value or "")
            except ValueError as ex:
                status.value = str(ex)
                status.color = CLR_SAIDA
                page.update()
                return
            state["registros"] = aplicar_importacao(
                state["registros"], novos,
                substituir=bool(chk_substituir.value),
            )
            salvar_registros(page, state["registros"])
            atualizar_lista_mes()
            _sync_dashboard_dia()
            _fechar(dlg)
            toast(f"Importado(s) {len(novos)} registro(s).")

        dlg.title = ft.Text("Importar registros")
        dlg.content = ft.Container(
            content=ft.Column(
                [
                    ft.Text("Cole um JSON ou CSV, ou toque em "
                            "'Carregar arquivo' para ler "
                            "horarios_import.json da pasta Documentos.",
                            size=12, color=CLR_MUTED),
                    input_tf,
                    chk_substituir,
                    status,
                ],
                spacing=8,
                tight=True,
            ),
            width=360,
        )
        dlg.actions = [
            ft.TextButton("Carregar arquivo", on_click=carregar_arquivo),
            ft.TextButton("Cancelar", on_click=lambda e: _fechar(dlg)),
            ft.FilledButton("Importar", on_click=confirmar),
        ]
        _abrir(dlg)

    def apagar_tudo(_):
        dlg = ft.AlertDialog(modal=True)

        def confirmar(sim):
            if sim:
                state["registros"] = []
                salvar_registros(page, [])
                atualizar_lista_mes()
                _sync_dashboard_dia()
                toast("Todos os registros foram apagados.")
            _fechar(dlg)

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
        _abrir(dlg)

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
                            secao_titulo(ft.Icons.SCHEDULE_ROUNDED,
                                         "Horário padrão da empresa"),
                            ft.Text(
                                "Usado como sugestão nos cartões de ponto e "
                                "no botão 'Preencher padrão'.",
                                size=12, color=CLR_MUTED,
                            ),
                            ft.Row([tf_padrao_entrada, tf_padrao_pausa_i],
                                   spacing=8),
                            ft.Row([tf_padrao_pausa_f, tf_padrao_saida],
                                   spacing=8),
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
                                "Exporta ou importa seus registros. "
                                "O template mostra o formato esperado.",
                                size=12, color=CLR_MUTED,
                            ),
                            ft.FilledTonalButton(
                                "Exportar registros",
                                icon=ft.Icons.FILE_DOWNLOAD_ROUNDED,
                                on_click=exportar,
                            ),
                            ft.FilledTonalButton(
                                "Importar registros",
                                icon=ft.Icons.FILE_UPLOAD_ROUNDED,
                                on_click=importar,
                            ),
                            ft.OutlinedButton(
                                "Baixar template",
                                icon=ft.Icons.DESCRIPTION_ROUNDED,
                                on_click=baixar_template,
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
    #                   Layout + NavigationBar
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
    _sync_dashboard_dia()
    atualizar_lista_mes()


if __name__ == "__main__":
    ft.run(main)
