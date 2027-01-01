# 🍕 Guia do primeiro cliente — Meu Pedido

Checklist para transformar a demonstração em sistema de uma pizzaria real
(piloto ou pagante). Marque cada item antes de divulgar o link ao cliente.

> **O que ainda NÃO existe:** pagamento online de verdade. Pix/cartão/dinheiro
> hoje são só a **escolha da forma de pagamento** (o cliente paga na entrega,
> na retirada ou no balcão/mesa). Gateway Pix/cartão online e aviso automático
> por WhatsApp são expansões futuras — não prometa isso ao cliente ainda.

## 1. Publicar online com banco permanente

- [ ] Criar um banco **PostgreSQL** (provedor da sua escolha) e guardar a
      `DATABASE_URL` dele. **Nunca** use o SQLite efêmero da demonstração
      para cliente real: ele pode resetar e apagar pedidos/cadastros.
- [ ] Publicar o código (GitHub → Vercel ou outro servidor Python) definindo
      as variáveis de ambiente abaixo **no painel do provedor** (nunca no
      código, nunca no GitHub):

| Variável | Para quê |
|---|---|
| `SECRET_KEY` | Chave secreta do Django (gere uma longa e aleatória) |
| `DJANGO_DEBUG` | `0` em produção |
| `DATABASE_URL` | PostgreSQL permanente: `postgresql://usuario:senha@host:5432/banco?sslmode=require` |
| `MEU_PEDIDO_DEMO` | `0` — não cria usuários/pedidos de demonstração |
| `ALLOWED_HOSTS` | Domínio do cliente, ex.: `pizzariadosol.com.br,.vercel.app` |
| `CSRF_TRUSTED_ORIGINS` | Ex.: `https://pizzariadosol.com.br,https://*.vercel.app` |

  Alternativa ao `DATABASE_URL`: variáveis `PGHOST`, `PGDATABASE`, `PGUSER`,
  `PGPASSWORD`, `PGPORT` e `PGSSLMODE`.
- [ ] Rodar as migrações no banco de produção: `python manage.py migrate`
      (na Vercel, a inicialização já migra; com `MEU_PEDIDO_DEMO=0` ela
      **não** popula demonstração).
- [ ] Rodar o seed de estrutura (cardápio inicial, mesas, configuração):
      `python manage.py seed` — com `MEU_PEDIDO_DEMO=0` ele **não** cria
      usuários demo nem pedidos de exemplo.

## 2. Segurança: sair do modo demonstração

- [ ] Criar o administrador do cliente e desativar os usuários demo
      (`admin`, `garcom`, `cozinha`, `caixa`, `cliente` — senhas públicas):
      ```bash
      python manage.py preparar_cliente
      ```
      Ele pede usuário e senha no terminal (a senha não aparece na tela),
      cria o admin e desativa os demo. Para só conferir:
      `python manage.py preparar_cliente --apenas-verificar`
- [ ] Abrir o **Painel** e confirmar que **não** aparece o aviso amarelo de
      "usuários de demonstração ativos com senha pública padrão".
- [ ] Cadastrar os funcionários reais em **Painel → Funcionários**
      (garçom, cozinha, caixa), cada um com sua senha. Desative quem sair.
- [ ] Conferir que `DJANGO_DEBUG=0` e que a `SECRET_KEY` de produção é
      diferente da de desenvolvimento.

## 3. Deixar a loja com a cara do cliente

- [ ] **Painel → Configuração da pizzaria**: nome, slogan, WhatsApp,
      telefone, endereço, **taxa de entrega**, **pedido mínimo** (0 = sem
      mínimo), horário de funcionamento, **cor principal** e **URL da logo**.
      Isso muda o topo, a página inicial, o rodapé, o carrinho e a impressão.
- [ ] **Painel → Produtos**: apagar/ajustar os itens de exemplo e cadastrar o
      cardápio real (pizzas e batatas com preços **P, M e G**; foto de exemplo
      ou **URL da imagem** com a foto real do produto).
- [ ] Revisar **Bordas**, **Adicionais** e **Cupons** (apagar os de exemplo
      `BEMVINDO10`/`PIZZA20`/`FRETE5` se o cliente não for usá-los).
- [ ] Conferir o número de **mesas** do salão (o padrão é 12).

## 4. Testar de ponta a ponta (antes de divulgar)

- [ ] Como cliente: cadastrar, montar pizza P/M/G com borda/adicionais,
      cupom, finalizar entrega e retirada, acompanhar o status.
- [ ] Como cozinha: pedido aparece, avançar status até pronto/entregue.
- [ ] Como garçom: abrir mesa, lançar pedido, imprimir **comanda 80mm**,
      pedir a conta, fechar com Pix/cartão/dinheiro (troco) e imprimir a
      **conta 80mm** na impressora real do cliente.
- [ ] Como caixa/admin: dashboard, relatórios, entregas e clientes.
- [ ] Testar no celular (cardápio, carrinho e salão são responsivos).

## 5. Treinar a equipe

- [ ] Garçom: abrir mesa (ícone verde = livre, vermelho = ocupada), lançar
      itens, enviar para a cozinha, solicitar/fechar conta.
- [ ] Cozinha: fila, observações em destaque, avançar status, imprimir comanda.
- [ ] Caixa/admin: fechar mesas, conferir relatórios, editar preços/produtos.
- [ ] Deixar um responsável do cliente sabendo trocar preço e desativar
      produto que acabou.

## 6. Suporte e backup

- [ ] Combinar canal de suporte (seu WhatsApp) e horário de atendimento.
- [ ] **Backup semanal** dos dados:
      ```bash
      python manage.py exportar_dados                 # JSON (padrão)
      python manage.py exportar_dados --formato csv   # pasta com CSVs
      ```
      Guarde o arquivo fora do servidor (ex.: seu Google Drive). Senhas nunca
      são exportadas. Além disso, ative o backup automático do provedor do
      PostgreSQL, se ele oferecer.
- [ ] Anotar onde estão: domínio, provedor, banco e variáveis (sem anotar
      senhas em texto puro compartilhado).

## 7. Combinado comercial (lembrete)

- [ ] Piloto com prazo e condição combinados por escrito (ex.: 30 dias).
- [ ] Implantação (configuração + cardápio + treinamento) e mensalidade
      (sistema no ar + suporte + atualizações) definidos antes de começar.
- [ ] Deixar claro o que está incluso e o que é expansão futura
      (pagamento online, aviso no WhatsApp, estoque, outras unidades).
