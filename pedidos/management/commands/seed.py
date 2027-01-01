"""Popula o banco com o cardápio inicial. Uso: python manage.py seed

É idempotente: pode rodar várias vezes sem duplicar produtos/usuários,
sem apagar preços/fotos editados no painel e sem reativar usuário demo
desativado nem resetar senha trocada.

Modo demonstração (settings.MEU_PEDIDO_DEMO, variável MEU_PEDIDO_DEMO):
ligado no uso local/demo, cria também cupons de exemplo, usuários demo
(senhas públicas, só para uso local), cliente e pedidos de exemplo.
Desligado (padrão quando há DATABASE_URL = cliente real), cria só
configuração da pizzaria, cardápio, bordas, adicionais, grupos e mesas —
nenhuma senha fraca. E mesmo em modo demo, se já existir um administrador
real (fora dos usuários demo), os usuários demo não são criados.
"""
from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.contrib.auth.models import Group, User
from django.core.management.base import BaseCommand
from django.utils import timezone

from pedidos.models import (
    Adicional, Borda, Categoria, ConfiguracaoPizzaria, ContaMesa, Cupom,
    ItemPedido, Mesa, Pedido, PerfilCliente, PerfilFuncionario, Produto,
)
from pedidos.seguranca import USUARIOS_DEMO

PIZZAS = [
    # nome, descrição, (preço P, preço M, preço G), preço promocional do M, destaque
    ("Calabresa", "Molho de tomate, muçarela, calabresa fatiada e cebola.", ("29.90", "45.00", "55.90"), '39.90', True),
    ("Muçarela", "Molho de tomate, muçarela, tomate e orégano.", ("30.00", "40.00", "56.00"), None, True),
    ("Portuguesa", "Muçarela, presunto, ovo, cebola, pimentão e azeitona.", ("39.00", "52.00", "72.80"), None, True),
    ("Frango com Catupiry", "Frango desfiado, catupiry original e muçarela.", ("35.90", "55.00", "67.10"), '47.90', True),
    ("Quatro Queijos", "Muçarela, provolone, parmesão e gorgonzola.", ("43.50", "58.00", "81.20"), None, False),
    ("Marguerita", "Molho de tomate, muçarela de búfala, manjericão fresco.", ("36.00", "48.00", "67.20"), None, False),
    ("Pepperoni", "Muçarela e pepperoni crocante.", ("42.80", "57.00", "79.80"), None, True),
    ("Vegetariana", "Muçarela, brócolis, milho, champignon, pimentão e cebola.", ("34.50", "46.00", "64.40"), None, False),
    ("Chocolate com Morango", "Pizza doce de chocolate ao leite com morangos frescos.", ("28.40", "44.00", "53.10"), '37.90', False),
]
BATATAS = [
    # nome, descrição, (preço P, preço M, preço G), emoji
    ("Batata Frita", "Porção de batata frita crocante com sal.", ("16.00", "22.00", "29.00"), "🍟"),
    ("Batata com Cheddar e Bacon", "Batata frita coberta com cheddar cremoso e bacon crocante.",
     ("19.00", "26.00", "34.00"), "🍟"),
]
BEBIDAS = [
    ("Coca-Cola 2L", "Refrigerante Coca-Cola garrafa de 2 litros.", "14.00", "🥤"),
    ("Guaraná Antarctica 2L", "Refrigerante de guaraná garrafa de 2 litros.", "12.00", "🥤"),
    ("Suco de Laranja 500ml", "Suco natural de laranja, feito na hora.", "10.00", "🍊"),
    ("Água Mineral 500ml", "Água mineral sem gás.", "4.00", "💧"),
    ("Coca-Cola Lata 350ml", "Refrigerante Coca-Cola lata.", "6.00", "🥤"),
]
ACOMPANHAMENTOS = [
    ("Pão de Alho", "Pão de alho gratinado com queijo (4 unidades).", "16.00", "🧄"),
    ("Frango a Passarinho", "Porção de frango a passarinho temperado.", "32.00", "🍗"),
    ("Salada Caesar", "Alface, croutons, parmesão e molho caesar.", "24.00", "🥗"),
    ("Brownie com Sorvete", "Brownie de chocolate com bola de sorvete de creme.", "18.00", "🍨"),
]
BORDAS = [
    ("Catupiry", "8.00"), ("Cheddar", "8.00"),
    ("Chocolate", "9.00"), ("Cream Cheese", "10.00"),
]
ADICIONAIS = [
    ("Queijo extra", "7.00"), ("Bacon crocante", "8.00"), ("Calabresa extra", "7.00"),
    ("Catupiry extra", "8.00"), ("Champignon", "6.00"), ("Azeitona", "4.00"),
    ("Milho verde", "4.00"), ("Cebola caramelizada", "5.00"),
]
CUPONS = [("BEMVINDO10", 10), ("PIZZA20", 20), ("FRETE5", 5)]
# Foto de exemplo de cada item (arquivos .svg texto, com a foto embutida
# em base64, em pedidos/static/pedidos/imagens/ — sobem ao GitHub).
IMAGENS = {
    "Calabresa": "pizza-calabresa.svg",
    "Muçarela": "pizza-mucarela.svg",
    "Portuguesa": "pizza-portuguesa.svg",
    "Frango com Catupiry": "pizza-frango-com-catupiry.svg",
    "Quatro Queijos": "pizza-quatro-queijos.svg",
    "Marguerita": "pizza-marguerita.svg",
    "Pepperoni": "pizza-pepperoni.svg",
    "Vegetariana": "pizza-vegetariana.svg",
    "Chocolate com Morango": "pizza-chocolate-com-morango.svg",
    "Batata Frita": "batata-frita.svg",
    "Batata com Cheddar e Bacon": "batata-com-cheddar-e-bacon.svg",
    "Pão de Alho": "pao-de-alho.svg",
    "Frango a Passarinho": "frango-a-passarinho.svg",
    "Salada Caesar": "salada-caesar.svg",
    "Brownie com Sorvete": "brownie-com-sorvete.svg",
    "Coca-Cola 2L": "coca-cola-2l.svg",
    "Guaraná Antarctica 2L": "guarana-antarctica-2l.svg",
    "Suco de Laranja 500ml": "suco-de-laranja-500ml.svg",
    "Água Mineral 500ml": "agua-mineral-500ml.svg",
    "Coca-Cola Lata 350ml": "coca-cola-lata-350ml.svg",
}


class Command(BaseCommand):
    help = ("Cria configuração, cardápio e mesas; em modo demonstração, "
            "também cupons/usuários demo e pedidos de exemplo.")

    def _salvar_produto(self, nome, defaults, precos_tamanho=None):
        """Cria o produto de exemplo sem apagar preços editados no painel.

        Se o produto já existe, atualiza descrição/tipo/categoria e só
        completa os preços P/M/G que ainda estiverem vazios.
        """
        defaults = {**defaults, "imagem": IMAGENS.get(nome, "")}
        produto, criado = Produto.objects.get_or_create(nome=nome, defaults=defaults)
        if criado:
            return produto
        for campo in ("categoria", "tipo", "descricao", "emoji", "ativo", "destaque"):
            if campo in defaults:
                setattr(produto, campo, defaults[campo])
        # Completa a foto de exemplo só se ainda estiver vazia:
        # imagem trocada no painel nunca é apagada pelo seed.
        if not produto.imagem and defaults["imagem"]:
            produto.imagem = defaults["imagem"]
        if precos_tamanho:
            for campo, valor in zip(("preco_p", "preco_m", "preco_g"), precos_tamanho):
                if getattr(produto, campo) is None:
                    setattr(produto, campo, Decimal(valor))
            if produto.preco_m:
                produto.preco = produto.preco_m
        produto.save()
        return produto

    def handle(self, *args, **options):
        demo = bool(getattr(settings, "MEU_PEDIDO_DEMO", True))
        # Configuração da pizzaria (registro único, padrões "Meu Pedido").
        ConfiguracaoPizzaria.atual()
        cat_pizzas, _ = Categoria.objects.get_or_create(nome="Pizzas", defaults={"ordem": 1})
        cat_batatas, _ = Categoria.objects.get_or_create(nome="Batatas", defaults={"ordem": 2})
        cat_bebidas, _ = Categoria.objects.get_or_create(nome="Bebidas", defaults={"ordem": 3})
        cat_acomp, _ = Categoria.objects.get_or_create(nome="Acompanhamentos", defaults={"ordem": 4})
        for categoria, ordem in ((cat_pizzas, 1), (cat_batatas, 2),
                                 (cat_bebidas, 3), (cat_acomp, 4)):
            if categoria.ordem != ordem:
                categoria.ordem = ordem
                categoria.save(update_fields=["ordem"])

        for nome, desc, (preco_p, preco_m, preco_g), promo, destaque in PIZZAS:
            self._salvar_produto(nome, {
                "categoria": cat_pizzas, "tipo": Produto.Tipo.PIZZA, "descricao": desc,
                "preco": Decimal(preco_m), "preco_p": Decimal(preco_p),
                "preco_m": Decimal(preco_m), "preco_g": Decimal(preco_g),
                "preco_promocional": Decimal(promo) if promo else None,
                "ativo": True, "destaque": destaque, "emoji": "🍕",
            }, precos_tamanho=(preco_p, preco_m, preco_g))
        for nome, desc, (preco_p, preco_m, preco_g), emoji in BATATAS:
            self._salvar_produto(nome, {
                "categoria": cat_batatas, "tipo": Produto.Tipo.BATATA, "descricao": desc,
                "preco": Decimal(preco_m), "preco_p": Decimal(preco_p),
                "preco_m": Decimal(preco_m), "preco_g": Decimal(preco_g),
                "ativo": True, "emoji": emoji,
            }, precos_tamanho=(preco_p, preco_m, preco_g))
        for nome, desc, preco, emoji in BEBIDAS:
            self._salvar_produto(nome, {
                "categoria": cat_bebidas, "tipo": Produto.Tipo.BEBIDA, "descricao": desc,
                "preco": Decimal(preco), "ativo": True, "emoji": emoji,
            })
        for nome, desc, preco, emoji in ACOMPANHAMENTOS:
            self._salvar_produto(nome, {
                "categoria": cat_acomp, "tipo": Produto.Tipo.ACOMPANHAMENTO,
                "descricao": desc, "preco": Decimal(preco), "ativo": True, "emoji": emoji,
            })
        for nome, preco in BORDAS:
            Borda.objects.update_or_create(nome=nome, defaults={"preco": Decimal(preco), "ativo": True})
        for nome, preco in ADICIONAIS:
            Adicional.objects.update_or_create(nome=nome, defaults={"preco": Decimal(preco), "ativo": True})
        if demo:
            for codigo, percentual in CUPONS:
                Cupom.objects.update_or_create(
                    codigo=codigo, defaults={"percentual": percentual, "ativo": True})

        # Usuários de demonstração (APENAS para uso local — troque as senhas).
        grupos = {nome: Group.objects.get_or_create(name=nome)[0]
                  for nome in ("Administrador", "Garçom", "Cozinha", "Caixa")}

        def funcionario(username, nome, senha, cargo, grupo, staff=False):
            usuario, criado = User.objects.get_or_create(
                username=username, defaults={"first_name": nome})
            if criado:
                # Só na criação: senha demo, ativo, grupo e cargo.
                # Usuário existente nunca é reativado nem tem a senha
                # resetada pelo seed (segurança do cliente real).
                usuario.set_password(senha)
                usuario.is_active = True
                if staff:
                    usuario.is_staff = usuario.is_superuser = True
                usuario.save()
                usuario.groups.set([grupos[grupo]])
                PerfilFuncionario.objects.update_or_create(
                    usuario=usuario, defaults={"cargo": cargo})
            return usuario

        # Usuários demo só em modo demonstração e se ainda não houver um
        # administrador real: produção nunca ganha senha fraca pelo seed.
        tem_admin_real = User.objects.filter(
            is_staff=True).exclude(username__in=USUARIOS_DEMO).exists()
        criar_demo = demo and not tem_admin_real
        garcom = None
        if criar_demo:
            admin = funcionario("admin", "Administrador", "admin123",
                                "administrador", "Administrador", staff=True)
            if not admin.email:
                admin.email = "admin@meupedido.local"
                admin.save(update_fields=["email"])
            funcionario("cozinha", "Equipe da Cozinha", "cozinha123",
                        "cozinha", "Cozinha")
            garcom = funcionario("garcom", "Carlos Garçom", "garcom123",
                                 "garcom", "Garçom")
            funcionario("caixa", "Paula Caixa", "caixa123", "caixa", "Caixa")
        elif demo and tem_admin_real:
            self.stdout.write(self.style.WARNING(
                "Administrador real detectado: usuários de demonstração "
                "NÃO foram criados/reativados."))

        # Mesas do salão (12 mesas).
        mesas = {}
        for numero in range(1, 13):
            mesas[numero], _ = Mesa.objects.get_or_create(
                numero=numero,
                defaults={"capacidade": 6 if numero in (3, 7, 10) else 4, "ativa": True})

        if criar_demo:
            cliente, criado = User.objects.get_or_create(
                username="cliente",
                defaults={"first_name": "Cliente Demonstração",
                          "email": "cliente@meupedido.local"})
            if criado:
                cliente.set_password("cliente123")
                cliente.save()
                PerfilCliente.objects.update_or_create(usuario=cliente, defaults={
                    "telefone": "(86) 99999-0000", "rua": "Rua das Flores",
                    "numero": "123", "bairro": "Centro", "cidade": "Pedro II",
                    "cep": "64255-000", "referencia": "Perto da praça",
                })
            agora = timezone.now()
            if not Pedido.objects.filter(origem__in=["entrega", "retirada"]).exists():
                self._pedidos_delivery_exemplo(cliente, agora)
            if garcom is not None and not ContaMesa.objects.exists():
                self._salao_exemplo(mesas, garcom, agora)

        self.stdout.write(self.style.SUCCESS(
            f"Seed concluído: {Produto.objects.count()} produtos, {Cupom.objects.count()} cupons, "
            f"{Mesa.objects.count()} mesas, {Pedido.objects.count()} pedidos, "
            f"{ContaMesa.objects.count()} contas de mesa (exemplos não são duplicados)."))
        if criar_demo:
            self._logins()
        else:
            self.stdout.write(
                "Modo cliente real (sem demonstração): nenhum usuário demo "
                "criado. Crie o administrador do cliente com "
                "'python manage.py preparar_cliente' e configure a pizzaria "
                "em Painel → Configuração da pizzaria.")

    def _pedido_com_itens(self, itens, **campos):
        """Cria pedido + itens calculando o preço no servidor (como no site)."""
        subtotal = Decimal("0.00")
        linhas = []
        for nome, tamanho, borda_nome, qtd in itens:
            produto = Produto.objects.get(nome=nome)
            borda = Borda.objects.filter(nome=borda_nome).first() if borda_nome else None
            unitario = produto.preco_por_tamanho(tamanho or "M") if produto.tem_tamanhos \
                else produto.preco_atual
            if borda:
                unitario += borda.preco
            subtotal += unitario * qtd
            linhas.append((produto, tamanho, borda_nome, qtd, unitario))
        campos.setdefault("subtotal", subtotal)
        campos.setdefault("total", subtotal + campos.get("taxa_entrega", Decimal("0.00")))
        pedido = Pedido.objects.create(**campos)
        for produto, tamanho, borda_nome, qtd, unitario in linhas:
            ItemPedido.objects.create(
                pedido=pedido, produto=produto, nome=produto.nome, tipo=produto.tipo,
                tamanho=tamanho, borda=borda_nome, preco_unitario=unitario, quantidade=qtd)
        return pedido

    def _salao_exemplo(self, mesas, garcom, agora):
        """Mesa 3 ocupada, mesa 7 aguardando conta e 1 conta fechada ontem."""
        conta3 = ContaMesa.objects.create(
            mesa=mesas[3], cliente_nome="Família Silva", numero_pessoas=4,
            garcom=garcom, status=ContaMesa.Status.ABERTA,
            aberta_em=agora - timedelta(minutes=45))
        self._pedido_com_itens(
            [("Calabresa", "G", "Catupiry", 1), ("Coca-Cola 2L", "", "", 1)],
            cliente=None, origem="salao", modalidade="salao", conta=conta3,
            garcom=garcom, status="em_preparacao", forma_pagamento="mesa",
            criado_em=agora - timedelta(minutes=40))

        conta7 = ContaMesa.objects.create(
            mesa=mesas[7], cliente_nome="Casal Oliveira", numero_pessoas=2,
            garcom=garcom, status=ContaMesa.Status.AGUARDANDO_CONTA,
            aberta_em=agora - timedelta(hours=1, minutes=20))
        self._pedido_com_itens(
            [("Marguerita", "M", "", 1), ("Suco de Laranja 500ml", "", "", 2)],
            cliente=None, origem="salao", modalidade="salao", conta=conta7,
            garcom=garcom, status="entregue", forma_pagamento="mesa",
            criado_em=agora - timedelta(hours=1))

        conta_fechada = ContaMesa.objects.create(
            mesa=mesas[5], cliente_nome="Turma da UESPI", numero_pessoas=5,
            garcom=garcom, status=ContaMesa.Status.FECHADA,
            aberta_em=agora - timedelta(days=1, hours=3),
            fechada_em=agora - timedelta(days=1, hours=1),
            incluir_taxa_servico=True, forma_pagamento="pix")
        self._pedido_com_itens(
            [("Portuguesa", "G", "", 1), ("Batata Frita", "M", "", 1),
             ("Guaraná Antarctica 2L", "", "", 1)],
            cliente=None, origem="salao", modalidade="salao", conta=conta_fechada,
            garcom=garcom, status="entregue", forma_pagamento="mesa",
            criado_em=agora - timedelta(days=1, hours=2, minutes=30))
        _sub, _taxa, _desc, total = conta_fechada.calcular()
        conta_fechada.total = total
        conta_fechada.valor_recebido = total
        conta_fechada.troco = Decimal("0.00")
        conta_fechada.save(update_fields=["total", "valor_recebido", "troco"])

    def _pedidos_delivery_exemplo(self, cliente, agora):
        exemplos = [
            # (status, modalidade, dias atrás, [(produto, tamanho, borda, qtd)], pagamento)
            ("recebido", "entrega", 0, [("Calabresa", "G", "Catupiry", 1), ("Coca-Cola 2L", "", "", 1)], "pix"),
            ("em_preparacao", "entrega", 0, [("Frango com Catupiry", "M", "Cheddar", 1)], "cartao"),
            ("pronto", "retirada", 0, [("Portuguesa", "M", "", 1), ("Batata Frita", "M", "", 1)], "dinheiro"),
            ("saiu_para_entrega", "entrega", 0, [("Pepperoni", "G", "", 1), ("Guaraná Antarctica 2L", "", "", 1)], "pix"),
            ("entregue", "entrega", 1, [("Muçarela", "M", "Catupiry", 2)], "pix"),
            ("entregue", "entrega", 3, [("Quatro Queijos", "G", "", 1), ("Pão de Alho", "", "", 1)], "cartao"),
            ("entregue", "retirada", 6, [("Marguerita", "P", "", 1)], "dinheiro"),
            ("entregue", "entrega", 12, [("Calabresa", "M", "", 1), ("Coca-Cola Lata 350ml", "", "", 2)], "pix"),
            ("entregue", "entrega", 20, [("Vegetariana", "M", "Cream Cheese", 1)], "cartao"),
        ]
        for status, modalidade, dias, itens, pagamento in exemplos:
            taxa = Decimal("7.00") if modalidade == "entrega" else Decimal("0.00")
            self._pedido_com_itens(
                itens, cliente=cliente, status=status, modalidade=modalidade,
                origem=modalidade,
                endereco_entrega="Rua das Flores, 123 — Centro, Pedro II"
                if modalidade == "entrega" else "",
                telefone="(86) 99999-0000", forma_pagamento=pagamento,
                desconto=Decimal("0.00"), taxa_entrega=taxa,
                criado_em=agora - timedelta(days=dias, hours=2))

    def _logins(self):
        self.stdout.write(
            "Logins de demonstração (só para uso local):\n"
            "  admin   / admin123    (painel administrativo)\n"
            "  garcom  / garcom123   (salão/mesas)\n"
            "  cozinha / cozinha123  (área da cozinha)\n"
            "  caixa   / caixa123    (painel + salão)\n"
            "  cliente / cliente123  (cliente com pedidos de exemplo)")
