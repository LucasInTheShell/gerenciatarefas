"""Lógica pura de cálculo de horas — sem dependências de UI."""

from datetime import datetime, timedelta


CONFIG_PADRAO = {
    "horas_contratuais_dia": 8.0,
    "valor_hora": 0.0,
    "multiplicador_extra": 1.5,
    "dias_uteis": [0, 1, 2, 3, 4],  # 0=segunda ... 6=domingo
    "horarios_padrao": {
        "entrada": "07:45",
        "pausa_inicio": "11:00",
        "pausa_fim": "12:30",
        "saida": "17:30",
    },
}


def parse_hora(txt):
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
    raise ValueError(f"Hora inválida: {txt!r}")


def fmt_horas(horas_decimal):
    sinal = "-" if horas_decimal < 0 else ""
    horas_decimal = abs(horas_decimal)
    h = int(horas_decimal)
    m = int(round((horas_decimal - h) * 60))
    if m == 60:
        h += 1
        m = 0
    return f"{sinal}{h:02d}:{m:02d}"


def calcular_registro(reg, cfg):
    try:
        d = datetime.strptime(reg["data"], "%Y-%m-%d").date()
    except Exception:
        return {"horas_trab": 0.0, "horas_contrato": 0.0, "horas_extras": 0.0}

    entrada = parse_hora(reg.get("entrada", ""))
    saida = parse_hora(reg.get("saida", ""))
    pi = parse_hora(reg.get("pausa_inicio", ""))
    pf = parse_hora(reg.get("pausa_fim", ""))

    trab = 0.0
    if entrada and saida:
        de = datetime.combine(d, entrada)
        ds = datetime.combine(d, saida)
        if ds < de:
            ds += timedelta(days=1)
        total = (ds - de).total_seconds() / 3600.0
        if pi and pf:
            dpi = datetime.combine(d, pi)
            dpf = datetime.combine(d, pf)
            if dpf < dpi:
                dpf += timedelta(days=1)
            total -= max(0.0, (dpf - dpi).total_seconds() / 3600.0)
        trab = max(0.0, total)

    dia_util = d.weekday() in cfg.get("dias_uteis", CONFIG_PADRAO["dias_uteis"])
    contrato = float(cfg.get("horas_contratuais_dia", 8.0)) if dia_util else 0.0

    override = reg.get("horas_contrato_override")
    if override not in (None, ""):
        try:
            contrato = float(override)
        except Exception:
            pass

    extras = max(0.0, trab - contrato)
    return {
        "horas_trab": trab,
        "horas_contrato": contrato,
        "horas_extras": extras,
    }


def resumo_periodo(registros, cfg):
    trab = contrato = extras = 0.0
    for r in registros:
        c = calcular_registro(r, cfg)
        trab += c["horas_trab"]
        contrato += c["horas_contrato"]
        extras += c["horas_extras"]
    return {
        "trab": trab,
        "contrato": contrato,
        "saldo": trab - contrato,
        "extras": extras,
    }
