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
