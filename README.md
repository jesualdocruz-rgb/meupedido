# 🍕 Meu Pedido — Sistema web para pizzaria

Sistema completo de pedidos para pizzaria, desenvolvido em **Python + Django**,
com **HTML5, CSS3, JavaScript e Bootstrap**, banco **SQLite** (padrão, pronto
para PostgreSQL) e layout responsivo para computador, tablet e celular.

> **Para rodar no Visual Studio Code (Windows), siga o arquivo
> [`PASSO_A_PASSO_VSCODE.md`](PASSO_A_PASSO_VSCODE.md)** — passo a passo numerado,
> do zero até abrir o site no navegador.

## Como rodar (resumo)

```bash
python -m venv .venv
# Windows (PowerShell):  .venv\Scripts\Activate.ps1
# Linux/macOS:           source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py seed
python manage.py runserver
```

Abra **http://127.0.0.1:8000/** no navegador.

## Logins de demonstração (apenas para uso local)

| Usuário   | Senha        | Acesso                                   |
|-----------|--------------|------------------------------------------|
| `admin`   | `admin123`   | Painel administrativo completo           |
| `cozinha` | `cozinha123` | Área de atendimento/cozinha              |
| `cliente` | `cliente123` | Cliente com pedidos de exemplo           |

⚠️ São senhas de demonstração local. Antes de publicar o sistema, troque as
senhas (ou crie seu próprio usuário com `python manage.py createsuperuser`) e
altere a `SECRET_KEY` em `meupedido/settings.py` (ou via variável de ambiente).

**Cupons de exemplo:** `BEMVINDO10` (10% OFF) e `PIZZA20` (20% OFF).

## O que o sistema faz

### Área do cliente
- Cadastro, login/logout e perfil com endereço de entrega;
- Página inicial com promoções e destaques;
- Cardápio digital (pizzas, bebidas e acompanhamentos) com busca e filtro;
- Pizza com tamanho **P/M/G** (P = 75% e G = 140% do preço M), borda recheada,
  ingredientes adicionais e observação — preço calculado no servidor;
- Carrinho: adicionar, alterar quantidade, remover, subtotal, taxa de entrega
  (R$ 7,00) e desconto;
- Cupons de desconto (aplicar/remover, com validação);
- Entrega ou retirada, endereço, pagamento (Pix, cartão ou dinheiro com troco);
- Acompanhamento do status em tempo real (atualiza sozinho) e histórico de pedidos.

### Área administrativa (`/painel/`, só para admin)
- Dashboard: pedidos de hoje, faturamento do dia/semana/mês, pedidos
  pendentes, ticket médio e total de clientes;
- CRUD completo de produtos, bordas, adicionais e cupons (preços e promoções);
- Gerenciamento de pedidos (detalhe, status, entregador, cancelamento);
- Clientes cadastrados (lista e detalhe com pedidos);
- Controle de entregas (prontos e a caminho, com endereço);
- Relatórios de vendas: faturamento diário (14 dias, com gráfico), semanal e mensal.

### Área de atendimento/cozinha (`/cozinha/`, grupo Cozinha ou admin)
- Fila de produção em ordem de chegada, itens e observações em destaque;
- Avançar status: **recebido (Novo) → em preparação (Cozinha) → pronto →
  saiu para entrega → entregue (Concluído)**; na retirada, pronto → entregue;
- Destaque visual para pedidos prontos e atualização automática da tela.

O Django Admin técnico também está disponível em `/admin-django/`.

## Estrutura do projeto

```
MeuPedido/
├── manage.py                  ← comandos do Django
├── requirements.txt           ← dependências (Django 5.2 LTS)
├── README.md                  ← este arquivo
├── PASSO_A_PASSO_VSCODE.md    ← guia para rodar no VS Code (Windows)
├── db.sqlite3                 ← banco já populado (pode apagar e recriar)
├── meupedido/                 ← configurações do projeto
│   ├── settings.py            ← banco, idioma, taxa de entrega etc.
│   └── urls.py
├── pedidos/                   ← aplicativo principal
│   ├── models.py              ← Produto, Borda, Adicional, Cupom, Pedido...
│   ├── views.py               ← cliente, painel admin e cozinha
│   ├── carrinho.py            ← carrinho na sessão (preço no servidor)
│   ├── forms.py / admin.py / tests.py
│   ├── management/commands/seed.py   ← python manage.py seed
│   ├── migrations/            ← migrações do banco
│   ├── templates/             ← telas (HTML)
│   └── static/pedidos/estilo.css
└── templates/base.html        ← layout geral (menu e rodapé)
```

## Comandos úteis

```bash
python manage.py runserver        # inicia o servidor local
python manage.py seed             # (re)popula cardápio, cupons e usuários demo
python manage.py createsuperuser  # cria seu próprio administrador
python manage.py test             # roda os testes automatizados
python manage.py check            # verifica o projeto
```

## Banco de dados: SQLite → PostgreSQL (opcional)

Por padrão o sistema usa SQLite (`db.sqlite3`), sem instalar nada. Para usar
PostgreSQL: descomente a linha do `psycopg` no `requirements.txt`, instale de
novo e defina as variáveis de ambiente `DB_ENGINE=postgresql`, `DB_NAME`,
`DB_USER`, `DB_PASSWORD`, `DB_HOST` e `DB_PORT` antes de rodar `migrate`
(detalhes em `meupedido/settings.py`).

## Próximos passos (opcionais, não incluídos nesta entrega)

- **GitHub:** versionar o código (`git init`, `git add .`, `git commit`,
  criar o repositório e `git push`). O `.gitignore` já ignora `.venv/`.
- **Publicação online (Render/Vercel):** o Django roda bem no Render
  (serviço web Python + PostgreSQL). Antes de publicar é preciso ajustar para
  produção: `DJANGO_DEBUG=0`, `SECRET_KEY` e `ALLOWED_HOSTS` por variável de
  ambiente, `python manage.py collectstatic`, servidor WSGI (ex.: gunicorn) e
  trocar as senhas de demonstração. A Vercel é voltada a sites estáticos e
  funções serverless, então para Django o Render costuma ser mais simples.
- Pagamento online de verdade (Pix/cartão via gateway), notificações por
  WhatsApp/e-mail e múltiplas unidades são expansões futuras.
