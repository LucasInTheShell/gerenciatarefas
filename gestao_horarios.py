"""
Gestão de Horários PJ
Aplicativo para registrar jornada de trabalho, calcular horas contratuais
e horas extras, e exportar os dados para JSON e Excel.
"""

import json
import os
import calendar
import tkinter as tk
from tkinter import messagebox, ttk, filedialog
from datetime import datetime, date, timedelta

import pandas as pd


ARQUIVO_DADOS = "horarios.json"
ARQUIVO_CONFIG = "config_horarios.json"

CONFIG_PADRAO = {
    "horas_contratuais_dia": 8.0,   # jornada diária esperada (horas)
    "valor_hora": 0.0,              # valor por hora normal (R$)
    "multiplicador_extra": 1.5,     # ex.: 1.5 = 50% de acréscimo
    "dias_uteis": [0, 1, 2, 3, 4],  # 0=segunda ... 6=domingo
}


# ---------------------- Persistência ----------------------

def carregar_config():
    if os.path.exists(ARQUIVO_CONFIG):
        try:
            with open(ARQUIVO_CONFIG, "r", encoding="utf-8") as f:
                data = json.load(f)
            cfg = CONFIG_PADRAO.copy()
            cfg.update(data)
            return cfg
        except Exception:
            pass
    return CONFIG_PADRAO.copy()


def salvar_config(cfg):
    with open(ARQUIVO_CONFIG, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=4, ensure_ascii=False)


def carregar_registros():
    if os.path.exists(ARQUIVO_DADOS):
        try:
            with open(ARQUIVO_DADOS, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return []
    return []


def salvar_registros(registros):
    with open(ARQUIVO_DADOS, "w", encoding="utf-8") as f:
        json.dump(registros, f, indent=4, ensure_ascii=False)


# ---------------------- Cálculos ----------------------

def _parse_hora(txt):
    if not txt:
        return None
    txt = txt.strip()
    if not txt:
        return None
    for fmt in ("%H:%M", "%H:%M:%S"):
        try:
            return datetime.strptime(txt, fmt).time()
        except ValueError:
            continue
    raise ValueError(f"Hora inválida: {txt!r} (use HH:MM)")


def _fmt_horas(horas_decimal):
    sinal = "-" if horas_decimal < 0 else ""
    horas_decimal = abs(horas_decimal)
    h = int(horas_decimal)
    m = int(round((horas_decimal - h) * 60))
    if m == 60:
        h += 1
        m = 0
    return f"{sinal}{h:02d}:{m:02d}"


def calcular_registro(reg, cfg):
    """Retorna dict com horas_trab, horas_contrato, horas_extras (decimais)."""
    try:
        d = datetime.strptime(reg["data"], "%Y-%m-%d").date()
    except Exception:
        return {"horas_trab": 0.0, "horas_contrato": 0.0, "horas_extras": 0.0}

    entrada = _parse_hora(reg.get("entrada", ""))
    saida = _parse_hora(reg.get("saida", ""))
    pausa_ini = _parse_hora(reg.get("pausa_inicio", ""))
    pausa_fim = _parse_hora(reg.get("pausa_fim", ""))

    horas_trab = 0.0
    if entrada and saida:
        dt_e = datetime.combine(d, entrada)
        dt_s = datetime.combine(d, saida)
        if dt_s < dt_e:
            dt_s += timedelta(days=1)
        total = (dt_s - dt_e).total_seconds() / 3600.0
        if pausa_ini and pausa_fim:
            dp_i = datetime.combine(d, pausa_ini)
            dp_f = datetime.combine(d, pausa_fim)
            if dp_f < dp_i:
                dp_f += timedelta(days=1)
            total -= max(0.0, (dp_f - dp_i).total_seconds() / 3600.0)
        horas_trab = max(0.0, total)

    dia_util = d.weekday() in cfg.get("dias_uteis", CONFIG_PADRAO["dias_uteis"])
    horas_contrato = float(cfg.get("horas_contratuais_dia", 8.0)) if dia_util else 0.0

    # Sobrescreve contratuais se houver override no registro
    if reg.get("horas_contrato_override") not in (None, ""):
        try:
            horas_contrato = float(reg["horas_contrato_override"])
        except Exception:
            pass

    horas_extras = max(0.0, horas_trab - horas_contrato)

    return {
        "horas_trab": horas_trab,
        "horas_contrato": horas_contrato,
        "horas_extras": horas_extras,
    }


# ---------------------- Interface ----------------------

class AppHorarios:
    def __init__(self, root):
        self.root = root
        self.root.title("Gestão de Horários PJ")
        self.root.geometry("1050x620")

        self.config = carregar_config()
        self.registros = carregar_registros()
        self.registros.sort(key=lambda r: r.get("data", ""))

        self._montar_ui()
        self._preencher_filtros()
        self.atualizar_tabela()

    # ------- UI -------
    def _montar_ui(self):
        style = ttk.Style()
        style.configure("TButton", padding=6)
        style.configure("Treeview", rowheight=24)

        topo = ttk.LabelFrame(self.root, text="Novo registro / Bater ponto")
        topo.pack(fill="x", padx=10, pady=8)

        hoje = date.today().strftime("%Y-%m-%d")

        ttk.Label(topo, text="Data (AAAA-MM-DD):").grid(row=0, column=0, padx=4, pady=4, sticky="e")
        self.e_data = ttk.Entry(topo, width=12)
        self.e_data.insert(0, hoje)
        self.e_data.grid(row=0, column=1, padx=4, pady=4)

        ttk.Label(topo, text="Entrada:").grid(row=0, column=2, padx=4, pady=4, sticky="e")
        self.e_entrada = ttk.Entry(topo, width=8)
        self.e_entrada.grid(row=0, column=3, padx=4, pady=4)

        ttk.Label(topo, text="Pausa início:").grid(row=0, column=4, padx=4, pady=4, sticky="e")
        self.e_pausa_i = ttk.Entry(topo, width=8)
        self.e_pausa_i.grid(row=0, column=5, padx=4, pady=4)

        ttk.Label(topo, text="Pausa fim:").grid(row=0, column=6, padx=4, pady=4, sticky="e")
        self.e_pausa_f = ttk.Entry(topo, width=8)
        self.e_pausa_f.grid(row=0, column=7, padx=4, pady=4)

        ttk.Label(topo, text="Saída:").grid(row=0, column=8, padx=4, pady=4, sticky="e")
        self.e_saida = ttk.Entry(topo, width=8)
        self.e_saida.grid(row=0, column=9, padx=4, pady=4)

        ttk.Label(topo, text="Observação:").grid(row=1, column=0, padx=4, pady=4, sticky="e")
        self.e_obs = ttk.Entry(topo, width=60)
        self.e_obs.grid(row=1, column=1, columnspan=7, padx=4, pady=4, sticky="we")

        ttk.Label(topo, text="Horas contrato (opcional):").grid(row=1, column=8, padx=4, pady=4, sticky="e")
        self.e_contrato = ttk.Entry(topo, width=8)
        self.e_contrato.grid(row=1, column=9, padx=4, pady=4)

        botoes = ttk.Frame(topo)
        botoes.grid(row=2, column=0, columnspan=10, pady=6, sticky="we")

        ttk.Button(botoes, text="Salvar registro", command=self.salvar_novo).pack(side="left", padx=4)
        ttk.Button(botoes, text="Bater Entrada", command=lambda: self.bater("entrada")).pack(side="left", padx=4)
        ttk.Button(botoes, text="Bater Pausa Início", command=lambda: self.bater("pausa_inicio")).pack(side="left", padx=4)
        ttk.Button(botoes, text="Bater Pausa Fim", command=lambda: self.bater("pausa_fim")).pack(side="left", padx=4)
        ttk.Button(botoes, text="Bater Saída", command=lambda: self.bater("saida")).pack(side="left", padx=4)
        ttk.Button(botoes, text="Limpar campos", command=self.limpar_campos).pack(side="left", padx=4)

        # Filtros e ações
        filtros = ttk.Frame(self.root)
        filtros.pack(fill="x", padx=10)

        ttk.Label(filtros, text="Mês:").pack(side="left")
        self.cb_mes = ttk.Combobox(filtros, width=10, state="readonly")
        self.cb_mes.pack(side="left", padx=4)
        self.cb_mes.bind("<<ComboboxSelected>>", lambda e: self.atualizar_tabela())

        ttk.Button(filtros, text="Atualizar", command=self.atualizar_tabela).pack(side="left", padx=4)
        ttk.Button(filtros, text="Editar selecionado", command=self.editar_selecionado).pack(side="left", padx=4)
        ttk.Button(filtros, text="Remover selecionado", command=self.remover_selecionado).pack(side="left", padx=4)
        ttk.Button(filtros, text="Configurações", command=self.abrir_config).pack(side="left", padx=4)
        ttk.Button(filtros, text="Exportar JSON+Excel", command=self.exportar).pack(side="right", padx=4)

        # Tabela
        cols = ("data", "dia", "entrada", "pausa_i", "pausa_f", "saida",
                "trab", "contrato", "extras", "obs")
        self.tree = ttk.Treeview(self.root, columns=cols, show="headings")
        titulos = {
            "data": "Data", "dia": "Dia",
            "entrada": "Entrada", "pausa_i": "Pausa ini", "pausa_f": "Pausa fim",
            "saida": "Saída", "trab": "Trabalhado", "contrato": "Contrato",
            "extras": "Extras", "obs": "Observação",
        }
        larguras = {
            "data": 90, "dia": 45, "entrada": 70, "pausa_i": 70, "pausa_f": 70,
            "saida": 70, "trab": 80, "contrato": 80, "extras": 80, "obs": 260,
        }
        for c in cols:
            self.tree.heading(c, text=titulos[c])
            anchor = "w" if c == "obs" else "center"
            self.tree.column(c, width=larguras[c], anchor=anchor)
        self.tree.pack(fill="both", expand=True, padx=10, pady=8)

        # Resumo
        self.lbl_resumo = ttk.Label(self.root, text="", font=("TkDefaultFont", 10, "bold"))
        self.lbl_resumo.pack(fill="x", padx=10, pady=(0, 10))

    # ------- Helpers -------
    def _preencher_filtros(self):
        meses = sorted({r["data"][:7] for r in self.registros if r.get("data")})
        atual = date.today().strftime("%Y-%m")
        if atual not in meses:
            meses.append(atual)
            meses.sort()
        self.cb_mes["values"] = ["(todos)"] + meses
        self.cb_mes.set(atual)

    def _mes_selecionado(self):
        val = self.cb_mes.get()
        return None if val in ("", "(todos)") else val

    def _registros_filtrados(self):
        mes = self._mes_selecionado()
        if not mes:
            return list(self.registros)
        return [r for r in self.registros if r.get("data", "").startswith(mes)]

    def limpar_campos(self):
        for e in (self.e_entrada, self.e_pausa_i, self.e_pausa_f, self.e_saida,
                  self.e_obs, self.e_contrato):
            e.delete(0, tk.END)
        self.e_data.delete(0, tk.END)
        self.e_data.insert(0, date.today().strftime("%Y-%m-%d"))

    def _achar_registro(self, data_str):
        for r in self.registros:
            if r.get("data") == data_str:
                return r
        return None

    # ------- Ações -------
    def salvar_novo(self):
        try:
            data_str = self.e_data.get().strip()
            datetime.strptime(data_str, "%Y-%m-%d")
        except Exception:
            messagebox.showerror("Erro", "Data inválida. Use AAAA-MM-DD.")
            return

        try:
            _parse_hora(self.e_entrada.get())
            _parse_hora(self.e_saida.get())
            _parse_hora(self.e_pausa_i.get())
            _parse_hora(self.e_pausa_f.get())
        except ValueError as ex:
            messagebox.showerror("Erro", str(ex))
            return

        override = self.e_contrato.get().strip()
        if override:
            try:
                float(override)
            except Exception:
                messagebox.showerror("Erro", "Horas contrato inválidas.")
                return

        reg = self._achar_registro(data_str) or {"data": data_str}
        reg["entrada"] = self.e_entrada.get().strip()
        reg["pausa_inicio"] = self.e_pausa_i.get().strip()
        reg["pausa_fim"] = self.e_pausa_f.get().strip()
        reg["saida"] = self.e_saida.get().strip()
        reg["observacao"] = self.e_obs.get().strip()
        reg["horas_contrato_override"] = override

        if reg not in self.registros:
            self.registros.append(reg)
        self.registros.sort(key=lambda r: r.get("data", ""))
        salvar_registros(self.registros)
        self._preencher_filtros()
        self.atualizar_tabela()
        self.limpar_campos()

    def bater(self, campo):
        try:
            data_str = self.e_data.get().strip()
            datetime.strptime(data_str, "%Y-%m-%d")
        except Exception:
            messagebox.showerror("Erro", "Data inválida. Use AAAA-MM-DD.")
            return

        agora = datetime.now().strftime("%H:%M")
        reg = self._achar_registro(data_str)
        if not reg:
            reg = {"data": data_str, "entrada": "", "pausa_inicio": "",
                   "pausa_fim": "", "saida": "", "observacao": "",
                   "horas_contrato_override": ""}
            self.registros.append(reg)
        reg[campo] = agora
        self.registros.sort(key=lambda r: r.get("data", ""))
        salvar_registros(self.registros)

        mapa = {"entrada": self.e_entrada, "pausa_inicio": self.e_pausa_i,
                "pausa_fim": self.e_pausa_f, "saida": self.e_saida}
        entry = mapa[campo]
        entry.delete(0, tk.END)
        entry.insert(0, agora)

        self._preencher_filtros()
        self.atualizar_tabela()

    def editar_selecionado(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showinfo("Editar", "Selecione um registro na tabela.")
            return
        data_str = self.tree.item(sel[0], "values")[0]
        reg = self._achar_registro(data_str)
        if not reg:
            return
        self.e_data.delete(0, tk.END); self.e_data.insert(0, reg.get("data", ""))
        self.e_entrada.delete(0, tk.END); self.e_entrada.insert(0, reg.get("entrada", ""))
        self.e_pausa_i.delete(0, tk.END); self.e_pausa_i.insert(0, reg.get("pausa_inicio", ""))
        self.e_pausa_f.delete(0, tk.END); self.e_pausa_f.insert(0, reg.get("pausa_fim", ""))
        self.e_saida.delete(0, tk.END); self.e_saida.insert(0, reg.get("saida", ""))
        self.e_obs.delete(0, tk.END); self.e_obs.insert(0, reg.get("observacao", ""))
        self.e_contrato.delete(0, tk.END); self.e_contrato.insert(0, str(reg.get("horas_contrato_override", "") or ""))

    def remover_selecionado(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showinfo("Remover", "Selecione um registro na tabela.")
            return
        data_str = self.tree.item(sel[0], "values")[0]
        if not messagebox.askyesno("Confirmar", f"Remover o registro de {data_str}?"):
            return
        self.registros = [r for r in self.registros if r.get("data") != data_str]
        salvar_registros(self.registros)
        self._preencher_filtros()
        self.atualizar_tabela()

    def atualizar_tabela(self):
        for i in self.tree.get_children():
            self.tree.delete(i)

        total_trab = total_contrato = total_extras = 0.0
        dias_semana = ["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"]

        for r in self._registros_filtrados():
            c = calcular_registro(r, self.config)
            total_trab += c["horas_trab"]
            total_contrato += c["horas_contrato"]
            total_extras += c["horas_extras"]

            try:
                d = datetime.strptime(r["data"], "%Y-%m-%d").date()
                dia_lbl = dias_semana[d.weekday()]
            except Exception:
                dia_lbl = ""

            self.tree.insert("", "end", values=(
                r.get("data", ""),
                dia_lbl,
                r.get("entrada", ""),
                r.get("pausa_inicio", ""),
                r.get("pausa_fim", ""),
                r.get("saida", ""),
                _fmt_horas(c["horas_trab"]),
                _fmt_horas(c["horas_contrato"]),
                _fmt_horas(c["horas_extras"]),
                r.get("observacao", ""),
            ))

        saldo = total_trab - total_contrato
        valor_hora = float(self.config.get("valor_hora", 0.0) or 0.0)
        mult = float(self.config.get("multiplicador_extra", 1.5) or 1.5)
        valor_extras = total_extras * valor_hora * mult

        resumo = (
            f"Trabalhado: {_fmt_horas(total_trab)}   |   "
            f"Contratual: {_fmt_horas(total_contrato)}   |   "
            f"Saldo: {_fmt_horas(saldo)}   |   "
            f"Extras: {_fmt_horas(total_extras)}"
        )
        if valor_hora > 0:
            resumo += f"   |   Valor extras: R$ {valor_extras:,.2f}"
        self.lbl_resumo.config(text=resumo)

    def exportar(self):
        if not self.registros:
            messagebox.showinfo("Exportar", "Nenhum registro para exportar.")
            return

        destino = filedialog.askdirectory(title="Escolha a pasta de destino") or "."

        dados = []
        for r in self.registros:
            c = calcular_registro(r, self.config)
            dados.append({
                "data": r.get("data", ""),
                "entrada": r.get("entrada", ""),
                "pausa_inicio": r.get("pausa_inicio", ""),
                "pausa_fim": r.get("pausa_fim", ""),
                "saida": r.get("saida", ""),
                "horas_trabalhadas": _fmt_horas(c["horas_trab"]),
                "horas_contrato": _fmt_horas(c["horas_contrato"]),
                "horas_extras": _fmt_horas(c["horas_extras"]),
                "horas_trab_dec": round(c["horas_trab"], 2),
                "horas_extras_dec": round(c["horas_extras"], 2),
                "observacao": r.get("observacao", ""),
            })

        json_path = os.path.join(destino, "horarios_export.json")
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(dados, f, indent=4, ensure_ascii=False)

        df = pd.DataFrame(dados)
        xlsx_path = os.path.join(destino, "horarios_export.xlsx")

        # Resumo mensal
        resumo_rows = []
        por_mes = {}
        for r in self.registros:
            mes = r.get("data", "")[:7]
            if not mes:
                continue
            c = calcular_registro(r, self.config)
            acc = por_mes.setdefault(mes, {"trab": 0.0, "contrato": 0.0, "extras": 0.0})
            acc["trab"] += c["horas_trab"]
            acc["contrato"] += c["horas_contrato"]
            acc["extras"] += c["horas_extras"]

        valor_hora = float(self.config.get("valor_hora", 0.0) or 0.0)
        mult = float(self.config.get("multiplicador_extra", 1.5) or 1.5)
        for mes, acc in sorted(por_mes.items()):
            resumo_rows.append({
                "mes": mes,
                "horas_trabalhadas": _fmt_horas(acc["trab"]),
                "horas_contrato": _fmt_horas(acc["contrato"]),
                "saldo": _fmt_horas(acc["trab"] - acc["contrato"]),
                "horas_extras": _fmt_horas(acc["extras"]),
                "valor_extras_R$": round(acc["extras"] * valor_hora * mult, 2),
            })
        df_resumo = pd.DataFrame(resumo_rows)

        with pd.ExcelWriter(xlsx_path) as writer:
            df.to_excel(writer, index=False, sheet_name="Registros")
            df_resumo.to_excel(writer, index=False, sheet_name="Resumo Mensal")

        messagebox.showinfo("Exportado",
                            f"Arquivos gerados em:\n{json_path}\n{xlsx_path}")

    # ------- Configuração -------
    def abrir_config(self):
        win = tk.Toplevel(self.root)
        win.title("Configurações")
        win.transient(self.root)
        win.grab_set()

        ttk.Label(win, text="Horas contratuais por dia:").grid(row=0, column=0, padx=6, pady=6, sticky="e")
        e_horas = ttk.Entry(win, width=10)
        e_horas.insert(0, str(self.config.get("horas_contratuais_dia", 8.0)))
        e_horas.grid(row=0, column=1, padx=6, pady=6)

        ttk.Label(win, text="Valor por hora (R$):").grid(row=1, column=0, padx=6, pady=6, sticky="e")
        e_valor = ttk.Entry(win, width=10)
        e_valor.insert(0, str(self.config.get("valor_hora", 0.0)))
        e_valor.grid(row=1, column=1, padx=6, pady=6)

        ttk.Label(win, text="Multiplicador hora extra:").grid(row=2, column=0, padx=6, pady=6, sticky="e")
        e_mult = ttk.Entry(win, width=10)
        e_mult.insert(0, str(self.config.get("multiplicador_extra", 1.5)))
        e_mult.grid(row=2, column=1, padx=6, pady=6)

        ttk.Label(win, text="Dias úteis:").grid(row=3, column=0, padx=6, pady=6, sticky="ne")
        frame_dias = ttk.Frame(win)
        frame_dias.grid(row=3, column=1, padx=6, pady=6, sticky="w")
        nomes = ["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"]
        vars_dias = []
        for i, nm in enumerate(nomes):
            v = tk.IntVar(value=1 if i in self.config.get("dias_uteis", []) else 0)
            ttk.Checkbutton(frame_dias, text=nm, variable=v).grid(row=0, column=i, padx=2)
            vars_dias.append(v)

        def salvar():
            try:
                self.config["horas_contratuais_dia"] = float(e_horas.get())
                self.config["valor_hora"] = float(e_valor.get())
                self.config["multiplicador_extra"] = float(e_mult.get())
                self.config["dias_uteis"] = [i for i, v in enumerate(vars_dias) if v.get() == 1]
            except Exception:
                messagebox.showerror("Erro", "Valores inválidos.")
                return
            salvar_config(self.config)
            self.atualizar_tabela()
            win.destroy()

        ttk.Button(win, text="Salvar", command=salvar).grid(row=4, column=0, columnspan=2, pady=10)


def main():
    root = tk.Tk()
    AppHorarios(root)
    root.mainloop()


if __name__ == "__main__":
    main()
