# InventarTI

Sistema web em Python para gerenciar o parque tecnologico de uma prefeitura, com:

- login por usuario da tabela `usuarios`
- busca rapida por `patrimonio` ou `responsavel`
- cadastro e edicao de dispositivos pela interface
- dashboard de dispositivos por secretaria
- exportacao dos resultados para Excel

## Estrutura de pastas

```text
Sistema interno/
├── web_app.py
├── .env.example
├── requirements.txt
├── templates/
│   ├── base.html
│   ├── login.html
│   └── dashboard.html
└── inventarti/
    ├── config.py
    ├── db.py
    ├── auth.py
    ├── repositories.py
    ├── services/
    │   └── exporter.py
```

## Preparacao

1. Crie e ative um ambiente virtual:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

2. Instale as dependencias:

```powershell
pip install -r requirements.txt
```

3. Copie o arquivo de ambiente e ajuste as credenciais:

```powershell
copy .env.example .env
```

Defina tambem `FLASK_SECRET_KEY` com um valor proprio.

## Executar (modo web)

```powershell
python web_app.py
```

Ou com duplo clique no arquivo `iniciar.bat` (ele cria `.venv`, instala dependencias, abre navegador e executa o sistema web).

URL local: `http://127.0.0.1:5000`

## Observacoes de banco

- A conexao usa `sslmode=prefer` por padrao para facilitar ambiente local.
- O login considera as colunas `login` e `senha` na tabela `usuarios`.
- A senha aceita:
  - texto puro (comparacao direta), ou
  - formato `sha256$<hash_hex>`.

Os usuarios podem ser cadastrados diretamente na tabela `usuarios` via pgAdmin (ou por uma tela de administracao no sistema, se voce quiser implementar depois).
