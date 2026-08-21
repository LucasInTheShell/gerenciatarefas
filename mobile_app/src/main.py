"""
Horários PJ — app mobile (Flet).
Rodar em desktop: `flet run src/main.py`
Gerar APK Android: `flet build apk` (dentro de mobile_app/).
"""

import json
from datetime import date, datetime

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


# ---------------------- App ----------------------

def main(page: ft.Page):
    page.title = "Horários PJ"
    page.theme_mode = ft.ThemeMode.SYSTEM
    page.padding = 0
    page.window_width = 420
    page.window_height = 780

    state = {
        "registros": carregar_registros(page),
        "config": carregar_config(page),
        "data_atual": hoje_iso(),
        "mes_atual": hoje_iso()[:7],
    }

    # --------- Snackbar helper ---------
    def toast(msg):
        page.open(ft.SnackBar(ft.Text(msg)))

    # ============ ABA HOJE ============
    lbl_data = ft.Text(size=18, weight=ft.FontWeight.BOLD)
    lbl_obs = ft.Text(size=13, color=ft.Colors.ON_SURFACE_VARIANT)

    campos_ponto = {
        "entrada": ft.TextField(label="Entrada", width=140, hint_text="HH:MM"),
        "pausa_inicio": ft.TextField(label="Pausa início", width=140, hint_text="HH:MM"),
        "pausa_fim": ft.TextField(label="Pausa fim", width=140, hint_text="HH:MM"),
        "saida": ft.TextField(label="Saída", width=140, hint_text="HH:MM"),
    }
    campo_obs = ft.TextField(label="Observação", multiline=True, min_lines=1, max_lines=3)

    lbl_trab_dia = ft.Text("00:00", size=32, weight=ft.FontWeight.BOLD)
    lbl_extras_dia = ft.Text("Extras: 00:00", size=14)
    lbl_contrato_dia = ft.Text("Contrato: 00:00", size=14)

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

    def sync_campos_do_dia():
        reg = registro_do_dia()
        for k, tf in campos_ponto.items():
            tf.value = reg.get(k, "") or ""
        campo_obs.value = reg.get("observacao", "") or ""
        lbl_data.value = data_por_extenso(state["data_atual"])
        c = calcular_registro(reg, state["config"])
        lbl_trab_dia.value = fmt_horas(c["horas_trab"])
        lbl_extras_dia.value = f"Extras: {fmt_horas(c['horas_extras'])}"
        lbl_contrato_dia.value = f"Contrato: {fmt_horas(c['horas_contrato'])}"
        page.update()

    def escolher_data(e):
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
            toast("Data inválida.")
            return
        reg = registro_do_dia()
        reg[campo] = agora_hm()
        upsert_registro(state["registros"], reg)
        salvar_registros(page, state["registros"])
        sync_campos_do_dia()
        atualizar_lista_mes()
        toast(f"{campo.replace('_', ' ').capitalize()}: {reg[campo]}")

    def salvar_dia(_):
        reg = registro_do_dia()
        for k, tf in campos_ponto.items():
            v = (tf.value or "").strip()
            if v:
                try:
                    parse_hora(v)
                except ValueError as ex:
                    toast(str(ex))
                    return
            reg[k] = v
        reg["observacao"] = (campo_obs.value or "").strip()
        upsert_registro(state["registros"], reg)
        salvar_registros(page, state["registros"])
        sync_campos_do_dia()
        atualizar_lista_mes()
        toast("Registro salvo.")

    def limpar_dia(_):
        reg = registro_do_dia()
        for k in ("entrada", "pausa_inicio", "pausa_fim", "saida", "observacao"):
            reg[k] = ""
        upsert_registro(state["registros"], reg)
        salvar_registros(page, state["registros"])
        sync_campos_do_dia()
        atualizar_lista_mes()
        toast("Registro limpo.")

    def _botao_ponto(label, campo, icon):
        return ft.Button(
            content=ft.Column(
                [ft.Icon(icon, size=22), ft.Text(label, size=12)],
                alignment=ft.MainAxisAlignment.CENTER,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                spacing=2,
            ),
            on_click=lambda e: bater(campo),
            height=70,
            expand=True,
        )

    aba_hoje = ft.Container(
        content=ft.Column(
            [
                ft.Row(
                    [
                        ft.IconButton(ft.Icons.CALENDAR_MONTH, on_click=escolher_data,
                                      tooltip="Trocar data"),
                        ft.Column([lbl_data, lbl_obs], spacing=2, expand=True),
                    ],
                ),
                ft.Container(
                    content=ft.Column(
                        [
                            lbl_trab_dia,
                            ft.Row(
                                [lbl_contrato_dia, lbl_extras_dia],
                                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                            ),
                        ],
                        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                    padding=12,
                    border_radius=12,
                    bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
                ),
                ft.Row(
                    [
                        _botao_ponto("Entrada", "entrada", ft.Icons.LOGIN),
                        _botao_ponto("Pausa", "pausa_inicio", ft.Icons.PAUSE),
                    ],
                    spacing=8,
                ),
                ft.Row(
                    [
                        _botao_ponto("Volta", "pausa_fim", ft.Icons.PLAY_ARROW),
                        _botao_ponto("Saída", "saida", ft.Icons.LOGOUT),
                    ],
                    spacing=8,
                ),
                ft.Divider(),
                ft.Text("Ajuste manual", size=13, weight=ft.FontWeight.BOLD),
                ft.Row(
                    [campos_ponto["entrada"], campos_ponto["pausa_inicio"]],
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                ),
                ft.Row(
                    [campos_ponto["pausa_fim"], campos_ponto["saida"]],
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                ),
                campo_obs,
                ft.Row(
                    [
                        ft.OutlinedButton("Limpar dia", icon=ft.Icons.DELETE_OUTLINE,
                                          on_click=limpar_dia, expand=True),
                        ft.FilledButton("Salvar", icon=ft.Icons.SAVE,
                                        on_click=salvar_dia, expand=True),
                    ],
                    spacing=8,
                ),
            ],
            spacing=12,
            scroll=ft.ScrollMode.AUTO,
        ),
        padding=16,
        expand=True,
    )

    # ============ ABA MÊS ============
    dd_mes = ft.Dropdown(label="Mês", width=160)
    lbl_resumo_mes = ft.Text("", size=14)
    lista_mes = ft.ListView(expand=True, spacing=6, padding=8)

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

            extras_txt = fmt_horas(c["horas_extras"])
            extras_color = ft.Colors.GREEN if c["horas_extras"] > 0 else ft.Colors.ON_SURFACE_VARIANT

            row = ft.Container(
                content=ft.Row(
                    [
                        ft.Column(
                            [
                                ft.Text(data_lbl, weight=ft.FontWeight.BOLD),
                                ft.Text(dia_lbl, size=11,
                                        color=ft.Colors.ON_SURFACE_VARIANT),
                            ],
                            spacing=0,
                            width=52,
                        ),
                        ft.Column(
                            [
                                ft.Text(
                                    f"{r.get('entrada', '--:--') or '--:--'}"
                                    f" → {r.get('saida', '--:--') or '--:--'}",
                                    size=13,
                                ),
                                ft.Text(
                                    f"Pausa: "
                                    f"{r.get('pausa_inicio', '') or '--'}"
                                    f"–{r.get('pausa_fim', '') or '--'}",
                                    size=11,
                                    color=ft.Colors.ON_SURFACE_VARIANT,
                                ),
                            ],
                            spacing=0,
                            expand=True,
                        ),
                        ft.Column(
                            [
                                ft.Text(fmt_horas(c["horas_trab"]),
                                        weight=ft.FontWeight.BOLD),
                                ft.Text(f"+{extras_txt}", size=11, color=extras_color),
                            ],
                            spacing=0,
                            horizontal_alignment=ft.CrossAxisAlignment.END,
                        ),
                    ],
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                ),
                padding=10,
                border_radius=10,
                bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
                on_click=lambda e, iso=r["data"]: carregar_data_no_editor(iso),
                ink=True,
            )
            lista_mes.controls.append(row)

        res = resumo_periodo(regs, state["config"])
        vh = float(state["config"].get("valor_hora", 0.0) or 0.0)
        mult = float(state["config"].get("multiplicador_extra", 1.5) or 1.5)
        valor_extras = res["extras"] * vh * mult
        linhas_resumo = [
            f"Trabalhado: {fmt_horas(res['trab'])}",
            f"Contratual: {fmt_horas(res['contrato'])}",
            f"Saldo: {fmt_horas(res['saldo'])}",
            f"Extras: {fmt_horas(res['extras'])}",
        ]
        if vh > 0:
            linhas_resumo.append(f"Valor extras: R$ {valor_extras:,.2f}")
        lbl_resumo_mes.value = "  •  ".join(linhas_resumo)
        page.update()

    def on_mes_change(e):
        state["mes_atual"] = dd_mes.value
        atualizar_lista_mes()

    dd_mes.on_change = on_mes_change

    aba_mes = ft.Container(
        content=ft.Column(
            [
                ft.Row(
                    [
                        dd_mes,
                        ft.IconButton(ft.Icons.REFRESH, on_click=lambda e: atualizar_lista_mes()),
                    ],
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                ),
                ft.Container(
                    content=lbl_resumo_mes,
                    padding=10,
                    border_radius=10,
                    bgcolor=ft.Colors.PRIMARY_CONTAINER,
                ),
                lista_mes,
            ],
            spacing=10,
            expand=True,
        ),
        padding=16,
        expand=True,
    )

    # ============ ABA CONFIG ============
    tf_horas_dia = ft.TextField(label="Horas contratuais / dia", width=200,
                                keyboard_type=ft.KeyboardType.NUMBER)
    tf_valor_hora = ft.TextField(label="Valor por hora (R$)", width=200,
                                 keyboard_type=ft.KeyboardType.NUMBER)
    tf_mult = ft.TextField(label="Multiplicador hora extra", width=200,
                           keyboard_type=ft.KeyboardType.NUMBER)
    chks_dias = []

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
            toast("Valores inválidos.")
            return
        salvar_config(page, state["config"])
        atualizar_lista_mes()
        sync_campos_do_dia()
        toast("Configuração salva.")

    for i, nm in enumerate(DIAS_SEMANA_CURTO):
        chks_dias.append(ft.Checkbox(label=nm))

    # ---- Export ----
    file_picker = ft.FilePicker()
    page.overlay.append(file_picker)

    def _payload_export():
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
        # Resumo mensal
        por_mes = {}
        for r in state["registros"]:
            mes = r.get("data", "")[:7]
            if not mes:
                continue
            c = calcular_registro(r, state["config"])
            acc = por_mes.setdefault(mes, {"trab": 0.0, "contrato": 0.0, "extras": 0.0})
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
        return {"registros": dados, "resumo_mensal": resumo,
                "config": state["config"],
                "gerado_em": datetime.now().isoformat(timespec="seconds")}

    def _salvar_arquivo_result(e):
        if not e.path:
            return
        try:
            payload = _payload_export()
            path = e.path
            if not path.lower().endswith((".json", ".csv")):
                path += ".json"
            if path.lower().endswith(".csv"):
                # CSV plano dos registros
                import csv
                with open(path, "w", newline="", encoding="utf-8") as f:
                    w = csv.DictWriter(f, fieldnames=list(payload["registros"][0].keys())
                                       if payload["registros"] else ["data"])
                    w.writeheader()
                    w.writerows(payload["registros"])
            else:
                with open(path, "w", encoding="utf-8") as f:
                    json.dump(payload, f, indent=2, ensure_ascii=False)
            toast(f"Exportado: {path}")
        except Exception as ex:
            toast(f"Falha ao exportar: {ex}")

    file_picker.on_result = _salvar_arquivo_result

    def exportar(_):
        if not state["registros"]:
            toast("Nada para exportar.")
            return
        file_picker.save_file(
            dialog_title="Salvar exportação",
            file_name=f"horarios_{date.today().strftime('%Y%m%d')}.json",
            allowed_extensions=["json", "csv"],
        )

    def apagar_tudo(_):
        def confirmar(e):
            if e.control.data == "sim":
                state["registros"] = []
                salvar_registros(page, [])
                atualizar_lista_mes()
                sync_campos_do_dia()
                toast("Todos os registros foram apagados.")
            page.close(dlg)

        dlg = ft.AlertDialog(
            modal=True,
            title=ft.Text("Apagar tudo?"),
            content=ft.Text("Isso remove todos os registros salvos."),
            actions=[
                ft.TextButton("Cancelar", data="nao", on_click=confirmar),
                ft.TextButton("Apagar", data="sim", on_click=confirmar),
            ],
        )
        page.open(dlg)

    aba_config = ft.Container(
        content=ft.Column(
            [
                ft.Text("Jornada", size=16, weight=ft.FontWeight.BOLD),
                tf_horas_dia,
                ft.Text("Dias úteis"),
                ft.Row(chks_dias, wrap=True),
                ft.Divider(),
                ft.Text("Hora extra", size=16, weight=ft.FontWeight.BOLD),
                tf_valor_hora,
                tf_mult,
                ft.FilledButton("Salvar configuração", icon=ft.Icons.SAVE,
                                on_click=salvar_cfg),
                ft.Divider(),
                ft.Text("Dados", size=16, weight=ft.FontWeight.BOLD),
                ft.FilledButton("Exportar registros",
                                icon=ft.Icons.FILE_DOWNLOAD, on_click=exportar),
                ft.OutlinedButton("Apagar tudo", icon=ft.Icons.DELETE_FOREVER,
                                  on_click=apagar_tudo,
                                  style=ft.ButtonStyle(color=ft.Colors.RED)),
            ],
            spacing=10,
            scroll=ft.ScrollMode.AUTO,
        ),
        padding=16,
        expand=True,
    )

    # ============ Layout ============
    abas = [aba_hoje, aba_mes, aba_config]
    body = ft.Container(content=abas[0], expand=True)

    def selecionar_aba(i):
        body.content = abas[i]
        page.navigation_bar.selected_index = i
        page.update()

    page.navigation_bar = ft.NavigationBar(
        selected_index=0,
        destinations=[
            ft.NavigationBarDestination(icon=ft.Icons.TODAY, label="Hoje"),
            ft.NavigationBarDestination(icon=ft.Icons.CALENDAR_VIEW_MONTH, label="Mês"),
            ft.NavigationBarDestination(icon=ft.Icons.SETTINGS, label="Ajustes"),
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
