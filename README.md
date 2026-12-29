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
| `garcom`  | `garcom123`  | Salão: mesas e pedidos das mesas         |
| `cozinha` | `cozinha123` | Área de atendimento/cozinha              |
| `caixa`   | `caixa123`   | Painel + salão (fechamento de mesas)     |
| `cliente` | `cliente123` | Cliente com pedidos de exemplo           |

Cada funcionário entra direto na área do seu cargo (garçom → salão,
cozinha → cozinha, caixa/admin → painel).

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

### Salão — garçom e mesas (`/salao/`, garçom, caixa e admin)
- Mapa com **12 mesas**: livre, ocupada e aguardando conta, com cliente,
  garçom, tempo de abertura e consumo atual;
- **Abertura de mesa** (nome do cliente opcional, número de pessoas e
  garçom responsável) e **fechamento** só com pagamento registrado
  (Pix, cartão ou dinheiro com troco calculado), taxa de serviço de
  **10% opcional** e desconto opcional;
- Garçom **lança pedidos na mesa** pelo cardápio (pizza P/M/G, borda,
  adicionais, observação; bebidas e acompanhamentos), com preço recalculado
  no servidor; vários pedidos por mesa, somando na conta;
- Pedido do salão entra na cozinha como **“Salão · Mesa X”**, com o garçom;
  status: recebido → em preparação → pronto para servir → servido na mesa;
- Botão **“Cliente pediu a conta”** e histórico de contas fechadas.

### Impressão (comanda da cozinha e conta do cliente)
- Cada pedido tem botão **“Imprimir comanda”** (salão, entrega e retirada):
  página em formato de bobina **80mm**, fonte grande, com mesa/origem,
  horário, itens, tamanho/borda/adicionais e observações em destaque.
  Ao enviar o pedido da mesa, o garçom já pode imprimir na hora;
- Botão **“Imprimir conta”** na mesa, no fechamento e no painel: itens,
  subtotal, taxa de serviço, desconto, total, pagamento e troco.
  Conta fechada pode ser reimpressa;
- A impressão abre a janela do navegador — escolha a impressora térmica
  de 80mm ou uma impressora comum configurada no computador.

### Área administrativa (`/painel/`, admin e caixa)
- Dashboard: vendas de hoje, faturamento do dia/semana/mês, pedidos
  pendentes, ticket médio, clientes, **mesas ocupadas**, **vendas do
  salão hoje** e funcionários ativos;
- **Funcionários** (só admin): cadastrar, editar, ativar/desativar e excluir,
  com nome, cargo (garçom, cozinha, caixa, administrador), usuário e senha;
  usuário duplicado é barrado e funcionário desativado não entra;
- **Mesas/Salão**: mapa, contas abertas e fechadas, com impressão da conta;
- CRUD completo de produtos, bordas, adicionais e cupons (só admin);
- Gerenciamento de pedidos (detalhe, origem/mesa, status, entregador,
  impressão da comanda) e clientes cadastrados;
- Controle de entregas (prontos e a caminho, com endereço);
- Relatórios de vendas: faturamento diário (14 dias, com gráfico), semanal
  e mensal, **incluindo as contas fechadas do salão sem dupla contagem**
  (o pedido da mesa não é somado de novo).

### Área de atendimento/cozinha (`/cozinha/`, grupo Cozinha ou admin)
- Fila de produção em ordem de chegada — delivery, retirada e **salão
  (mesa e garçom identificados)** — itens e observações em destaque;
- Avançar status: **recebido (Novo) → em preparação (Cozinha) → pronto →
  saiu para entrega → entregue (Concluído)**; na retirada e no salão,
  pronto → entregue/servido na mesa;
- Botão **“Imprimir comanda”** em cada pedido, destaque visual para pedidos
  prontos e atualização automática da tela.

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
│   ├── models.py              ← Produto, Pedido, Mesa, ContaMesa, funcionário...
│   ├── views.py               ← cliente, painel admin e cozinha
│   ├── carrinho.py            ← carrinho na sessão (preço no servidor)
│   ├── forms.py / admin.py / tests.py
│   ├── management/commands/seed.py   ← python manage.py seed
│   ├── migrations/            ← migrações do banco
│   ├── templates/             ← telas (HTML)
│   └── static/pedidos/estilo.css
└── templates/base.html        ← layout geral (menu e rodapé)
```

## Atualizando uma cópia antiga do projeto

Se você já tinha o Meu Pedido rodando e baixou a versão nova (com garçom e
mesas), **não apague seu banco**: substitua os arquivos do projeto e rode:

```bash
python manage.py migrate   # cria mesas/contas/funcionários sem apagar pedidos
python manage.py seed      # cria as 12 mesas e os logins garcom/caixa
```

Os pedidos antigos são mantidos e ganham a origem (entrega/retirada)
automaticamente. O seed pode rodar de novo sem duplicar nada.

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

## Publicação online (Vercel)

O projeto já está preparado para a Vercel: `api/index.py` expõe o Django
como função Python, o `vercel.json` direciona todas as rotas para ele e o
WhiteNoise serve os arquivos estáticos. Código no GitHub:
https://github.com/jesualdocruz-rgb/meupedido

⚠️ **Banco de demonstração efêmero:** online, o SQLite fica em `/tmp` e é
recriado com os dados de exemplo (seed) a cada inicialização a frio.
Pedidos e cadastros feitos online podem ser apagados quando a instância
reinicia — serve para demonstrar/apresentar, não para guardar dados de
verdade. Para produção real, use PostgreSQL (seção acima).

## Próximos passos (opcionais)

- Pagamento online de verdade (Pix/cartão via gateway), notificações por
  WhatsApp/e-mail e múltiplas unidades são expansões futuras.
