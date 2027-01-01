# 🍕 Meu Pedido — Sistema web para pizzaria

Sistema completo de pedidos para pizzaria, desenvolvido em **Python + Django**,
com **HTML5, CSS3, JavaScript e Bootstrap**, banco **SQLite** (padrão, pronto
para PostgreSQL) e layout responsivo para computador, tablet e celular.

> **Para rodar no Visual Studio Code (Windows), siga o arquivo
> [`PASSO_A_PASSO_VSCODE.md`](PASSO_A_PASSO_VSCODE.md)** — passo a passo numerado,
> do zero até abrir o site no navegador.
>
> **Para vender/implantar numa pizzaria real, siga o
> [`GUIA_PRIMEIRO_CLIENTE.md`](GUIA_PRIMEIRO_CLIENTE.md)** — checklist de
> publicação, banco permanente, segurança, configuração da loja e backup.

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

⚠️ São senhas de demonstração local. Antes de atender cliente real, rode
`python manage.py preparar_cliente` (cria o administrador do cliente e
desativa os usuários demo) e defina `SECRET_KEY`, `DJANGO_DEBUG=0`,
`DATABASE_URL` e `MEU_PEDIDO_DEMO=0` nas variáveis de ambiente. Se algum
usuário demo continuar ativo com a senha padrão, o painel mostra um aviso
amarelo de segurança.

**Cupons de exemplo:** `BEMVINDO10` (10% OFF) e `PIZZA20` (20% OFF).

## O que o sistema faz

### Área do cliente
- Cadastro, login/logout e perfil com endereço de entrega;
- Página inicial com promoções e destaques;
- Cardápio digital (pizzas, batatas, bebidas e acompanhamentos) com busca e filtro;
- **Foto de exemplo em cada item** (20 imagens `.svg` em
  `pedidos/static/pedidos/imagens/`, arquivos texto com a foto embutida
  em base64 — assim as fotos sobem ao GitHub e vão junto no deploy;
  os `.jpg` originais também ficam na pasta/ZIP): aparecem na página inicial
  (promoções/destaques), nos cartões do cardápio, na tela de montar
  pizza/batata, no lançamento do garçom e como miniatura na lista de
  produtos do painel. Para trocar a foto de um produto, vá em
  **Painel → Produtos → Editar** e altere o campo **“Imagem de
  exemplo”** para o nome de outro arquivo `.svg`/`.jpg` dessa pasta, ou preencha
  **“URL da imagem”** para usar uma foto da internet (a URL tem
  prioridade). Produto novo sem foto usa automaticamente uma imagem
  genérica da categoria, sem imagem quebrada;
- **Pizzas e batatas com tamanhos P, M e G**, cada tamanho com **preço
  próprio editável no painel** (ex.: Batata Frita P R$ 16,00 • M R$ 22,00
  • G R$ 29,00; Batata com Cheddar e Bacon P R$ 19,00 • M R$ 26,00 •
  G R$ 34,00). Pizza ainda tem borda recheada, ingredientes adicionais e
  observação; batata não pede borda. Preço calculado no servidor;
- Carrinho: adicionar, alterar quantidade, remover, subtotal, taxa de entrega
  (R$ 7,00) e desconto;
- Cupons de desconto (aplicar/remover, com validação);
- Entrega ou retirada, endereço, pagamento (Pix, cartão ou dinheiro com troco);
- Acompanhamento do status em tempo real (atualiza sozinho) e histórico de pedidos.

### Salão — garçom e mesas (`/salao/`, garçom, caixa e admin)
- Mapa com **12 mesas com ícone de mesa** (tampo e cadeiras, número no
  centro): **verde = livre**, **vermelha = ocupada** e amarela =
  aguardando conta, com legenda, cliente, garçom, tempo de abertura e
  consumo atual;
- **Abertura de mesa** (nome do cliente opcional, número de pessoas e
  garçom responsável) e **fechamento** só com pagamento registrado
  (Pix, cartão ou dinheiro com troco calculado), taxa de serviço de
  **10% opcional** e desconto opcional;
- Garçom **lança pedidos na mesa** pelo cardápio (pizza e batata P/M/G,
  borda e adicionais na pizza, observação; bebidas e acompanhamentos),
  com preço recalculado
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
- **Configuração da pizzaria** (só admin, `/painel/configuracao/`): nome,
  slogan, WhatsApp/telefone, endereço, **taxa de entrega**, **pedido
  mínimo**, horário de funcionamento, **cor principal** e **logo por URL**.
  Aparece no topo/home/rodapé do cliente, no carrinho (taxa e mínimo
  valendo de verdade no checkout) e na conta/comanda impressa — é o que
  transforma a demonstração na loja de cada cliente;
- Dashboard: vendas de hoje, faturamento do dia/semana/mês, pedidos
  pendentes, ticket médio, clientes, **mesas ocupadas**, **vendas do
  salão hoje** e funcionários ativos;
- **Funcionários** (só admin): cadastrar, editar, ativar/desativar e excluir,
  com nome, cargo (garçom, cozinha, caixa, administrador), usuário e senha;
  usuário duplicado é barrado e funcionário desativado não entra;
- **Mesas/Salão**: mapa, contas abertas e fechadas, com impressão da conta;
- CRUD completo de produtos, bordas, adicionais e cupons (só admin).
  Em **Painel → Produtos → Editar**, pizza e batata têm os campos
  **Preço P, Preço M e Preço G** (obrigatórios, maiores que zero); a lista
  de produtos mostra os três preços e o novo preço vale já no próximo
  pedido do cliente e do garçom. Bebida/acompanhamento usa preço único;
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
├── GUIA_PRIMEIRO_CLIENTE.md   ← checklist para implantar numa pizzaria real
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

Se você já tinha o Meu Pedido rodando e baixou a versão nova, **não apague
seu banco**: substitua os arquivos do projeto e rode:

```bash
python manage.py migrate   # cria mesas/contas/funcionários e os preços P/M/G
python manage.py seed      # mesas, logins garcom/caixa e a nova batata
```

Os pedidos antigos são mantidos. Pizzas e batatas antigas ganham preço
P, M e G automaticamente (o preço atual vira o M; P = 75% e G = 140%),
e depois é só editar cada tamanho em **Painel → Produtos**. O seed pode
rodar de novo sem duplicar nada e sem apagar preços que você editou.

## Comandos úteis

```bash
python manage.py runserver        # inicia o servidor local
python manage.py seed             # cardápio/mesas/config; demo só em modo demo
python manage.py preparar_cliente # cria admin do cliente e desativa usuários demo
python manage.py exportar_dados   # backup JSON (ou --formato csv) sem senhas
python manage.py createsuperuser  # cria seu próprio administrador
python manage.py test             # roda os testes automatizados
python manage.py check            # verifica o projeto
```

## Banco de dados: SQLite local → PostgreSQL permanente (cliente real)

Por padrão o sistema usa SQLite (`db.sqlite3`), sem instalar nada — ótimo
para desenvolver e demonstrar. Para cliente real, use PostgreSQL permanente
(o `psycopg` já está no `requirements.txt`) definindo **uma** destas opções
nas variáveis de ambiente do provedor:

1. **`DATABASE_URL`** (recomendado, formato que os provedores entregam):
   `postgresql://usuario:senha@host:5432/banco?sslmode=require`
2. Variáveis `PGHOST`, `PGDATABASE`, `PGUSER`, `PGPASSWORD`, `PGPORT`,
   `PGSSLMODE` (ou o formato antigo `DB_ENGINE=postgresql` + `DB_NAME`,
   `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT`).

Depois rode `python manage.py migrate` e `python manage.py seed` com
`MEU_PEDIDO_DEMO=0` (padrão quando há `DATABASE_URL`): o seed cria
configuração, cardápio inicial e mesas **sem** usuários demo, cupons de
exemplo nem pedidos fictícios, e nunca reativa usuário demo desativado nem
reseta senha trocada.

### Variáveis de ambiente de produção

| Variável | Valor |
|---|---|
| `SECRET_KEY` | chave longa e aleatória (só no provedor, nunca no código) |
| `DJANGO_DEBUG` | `0` |
| `DATABASE_URL` | URL do PostgreSQL permanente |
| `MEU_PEDIDO_DEMO` | `0` |
| `ALLOWED_HOSTS` | domínio do cliente (ex.: `pizzariadosol.com.br,.vercel.app`) |
| `CSRF_TRUSTED_ORIGINS` | ex.: `https://pizzariadosol.com.br,https://*.vercel.app` |

## Publicação online (Vercel)

O projeto já está preparado para a Vercel: `api/index.py` expõe o Django
como função Python, o `vercel.json` direciona todas as rotas para ele e o
WhiteNoise serve os arquivos estáticos. Código no GitHub:
https://github.com/jesualdocruz-rgb/meupedido

⚠️ **Sem `DATABASE_URL`, o banco online é demonstração efêmera:** o SQLite
fica em `/tmp` e é recriado com os dados de exemplo (seed) a cada
inicialização a frio. Pedidos e cadastros podem ser apagados quando a
instância reinicia — serve para demonstrar/apresentar. Para cliente real,
defina `DATABASE_URL` (PostgreSQL permanente) + `MEU_PEDIDO_DEMO=0` nas
variáveis da Vercel: aí a inicialização só roda as migrações, sem seed de
demonstração. Passo a passo completo no `GUIA_PRIMEIRO_CLIENTE.md`.

## Próximos passos (opcionais)

- Pagamento online de verdade (Pix/cartão via gateway), notificações por
  WhatsApp/e-mail e múltiplas unidades são expansões futuras.
