# Horários PJ — App mobile (Flet)

App em Python (Flet) pra bater ponto e controlar horas contratuais / horas
extras direto no celular. Uso pessoal.

Estrutura:
```
mobile_app/
├── pyproject.toml
└── src/
    ├── main.py            # UI Flet
    └── horarios_core.py   # lógica pura de cálculo
```

## 1. Rodar no computador (para desenvolver / testar)

Requer Python 3.9+.

```bash
cd mobile_app
python -m venv .venv
# Linux/Mac:
source .venv/bin/activate
# Windows:
# .venv\Scripts\activate
pip install "flet>=0.25.0"
flet run src/main.py
```

Isso abre uma janela desktop simulando o app. Também dá pra testar no
próprio celular sem gerar APK usando o app **Flet** da Play Store e
rodando `flet run --android src/main.py` no PC (celular na mesma rede
Wi-Fi).

## 2. Gerar o APK Android

O `flet build apk` usa Flutter por baixo dos panos. Preparação (uma vez só):

1. Instalar **Python 3.9+** e o pacote `flet`:
   ```bash
   pip install "flet>=0.25.0"
   ```
2. Instalar o **Flutter SDK** (stable): https://docs.flutter.dev/get-started/install
   Depois de instalar, adicionar `flutter/bin` no PATH e rodar:
   ```bash
   flutter doctor
   ```
   Precisa aparecer `Flutter` e `Android toolchain` ok. Se pedir aceitar
   licenças: `flutter doctor --android-licenses`.
3. Instalar o **Android Studio** (para o SDK do Android e o toolchain).
   No primeiro `flutter doctor` ele diz o que falta.
4. Instalar o **JDK 17** (recomendado pelo Flutter atual).

Com tudo pronto, dentro da pasta `mobile_app/`:

```bash
flet build apk
```

O APK final sai em:
```
mobile_app/build/apk/app-release.apk
```

Copia esse arquivo pro celular (Google Drive, cabo USB, etc.) e instala.
No Android moderno é preciso permitir "Instalar apps de fontes
desconhecidas" pro app que você usou para abrir o `.apk` (Files, Drive…).

### Alternativa sem instalar Flutter no seu PC

Se não quiser configurar Flutter localmente, dá pra rodar o build no
GitHub Actions. Peça pra mim adicionar um workflow `.github/workflows/build-apk.yml`
que compila o APK a cada push e disponibiliza como artifact para download.

## Importar / Exportar

Na aba **Ajustes → Dados** há quatro botões:

- **Exportar registros** — salva `horarios_<timestamp>.json` e `.csv` na
  pasta Documentos.
- **Importar registros** — abre um diálogo onde você pode colar um JSON
  ou CSV, ou tocar em "Carregar arquivo" para ler `horarios_import.json`
  (ou `.csv`, ou `horarios_template.json`) da pasta Documentos. Marque
  "Substituir todos os registros" se quiser trocar tudo em vez de mesclar
  por data.
- **Baixar template** — gera `horarios_template.json` e `.csv` na pasta
  Documentos com 3 registros de exemplo. Use como base para importar.
- **Apagar tudo** — remove todos os registros do aparelho.

### Formato do template

JSON:
```json
{
  "registros": [
    {
      "data": "2026-08-24",
      "entrada": "07:45",
      "pausa_inicio": "11:00",
      "pausa_fim": "12:30",
      "saida": "17:30",
      "observacao": ""
    }
  ]
}
```

CSV (cabeçalho na primeira linha):
```csv
data,entrada,pausa_inicio,pausa_fim,saida,observacao
2026-08-24,07:45,11:00,12:30,17:30,
```

Regras: `data` no formato `AAAA-MM-DD` (obrigatório), horários no formato
`HH:MM` (podem ficar em branco). Datas duplicadas: se você desmarcar
"Substituir", a versão nova vence.

## Testes

```bash
cd mobile_app
python tests/test_smoke.py
```

Cobre: cálculo de horas, parser de horário, storage, boot completo da UI
com clique/long-press nos 4 cards, troca de abas, geração e re-parse do
template, validação de erros do importador, merge x replace e o fluxo
inteiro de importar via arquivo.

## Onde os dados ficam guardados

O app grava tudo no `client_storage` do próprio celular (arquivo interno
do app, sandbox). Se desinstalar o app, os dados vão junto. Use o botão
**Exportar registros** (aba Ajustes) para gerar um JSON/CSV de backup.

## Cálculos

- Trabalhado no dia = (saída − entrada) − (pausa_fim − pausa_início).
- Turno que atravessa meia-noite é suportado (ex.: 22:00 → 06:00 = 8h).
- Em dias úteis (configurável), horas > jornada contratual viram extras.
- Em dias não úteis, tudo o que foi trabalhado é hora extra.
- Valor das extras = horas_extras × valor_hora × multiplicador.
