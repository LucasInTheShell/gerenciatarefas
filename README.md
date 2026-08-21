# gerenciador de tarefas
Sistema para gestão de tempo por tarefa/cliente com interface intuitiva.

Desenvolvido com apoio do DeepSeek Chat para otimização de código

## 🚀 Tecnologias
- Python 3
- Tkinter (Interface)
- Pandas (Exportação de dados)
- PyInstaller (Executável)

## ⚙️ Como Executar
execute arquivo .exe localizado em:
dist\project.exe


ou execute através do terminal

```bash
pip install -r requirements.txt
python project.py
```

## 📱 App mobile (APK Android)

Também há uma versão mobile em Flet dentro de `mobile_app/`.
Veja `mobile_app/README.md` para rodar e gerar o APK
(`flet build apk` local ou via GitHub Actions em `.github/workflows/build-apk.yml`).

## 🕒 Gestão de Horários PJ (`gestao_horarios.py`)

App para quem trabalha como PJ com jornada contratual e cobra hora extra.
Permite bater ponto, calcular horas normais/extras e exportar tudo.

### Recursos
- Registro diário: entrada, pausa (início/fim), saída e observação.
- Botões "Bater Entrada / Pausa / Saída" que preenchem com o horário atual.
- Configuração da jornada contratual diária, dias úteis, valor da hora e
  multiplicador de hora extra (ex.: 1,5 = 50% de acréscimo).
- Cálculo automático por dia e resumo mensal (horas trabalhadas, contratuais,
  saldo, horas extras e valor a receber pelas extras).
- Persistência local em `horarios.json` e `config_horarios.json`.
- Exportação para `horarios_export.json` e `horarios_export.xlsx` (com aba
  "Registros" e aba "Resumo Mensal").

### Executar

```bash
pip install -r requirements.txt
python gestao_horarios.py
```


