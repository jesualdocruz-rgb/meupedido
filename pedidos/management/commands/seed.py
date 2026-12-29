"""Popula o banco com dados de demonstração. Uso: python manage.py seed

É idempotente: pode rodar várias vezes sem duplicar produtos/usuários.
Os pedidos de exemplo só são criados na primeira execução.
"""
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth.models import Group, User
from django.core.management.base import BaseCommand
from django.utils import timezone

from pedidos.models import (
    Adicional, Borda, Categoria, Cupom, ItemPedido, Pedido, PerfilCliente, Produto,
)

PIZZAS = [
    # nome, descrição, preço M, preço promocional, destaque
    ("Calabresa", "Molho de tomate, muçarela, calabresa fatiada e cebola.", "45.00", "39.90", True),
    ("Muçarela", "Molho de tomate, muçarela, tomate e orégano.", "40.00", None, True),
    ("Portuguesa", "Muçarela, presunto, ovo, cebola, pimentão e azeitona.", "52.00", None, True),
    ("Frango com Catupiry", "Frango desfiado, catupiry original e muçarela.", "55.00", "47.90", True),
    ("Quatro Queijos", "Muçarela, provolone, parmesão e gorgonzola.", "58.00", None, False),
    ("Marguerita", "Molho de tomate, muçarela de búfala, manjericão fresco.", "48.00", None, False),
    ("Pepperoni", "Muçarela e pepperoni crocante.", "57.00", None, True),
    ("Vegetariana", "Muçarela, brócolis, milho, champignon, pimentão e cebola.", "46.00", None, False),
    ("Chocolate com Morango", "Pizza doce de chocolate ao leite com morangos frescos.", "44.00", "37.90", False),
]
BEBIDAS = [
    ("Coca-Cola 2L", "Refrigerante Coca-Cola garrafa de 2 litros.", "14.00", "🥤"),
    ("Guaraná Antarctica 2L", "Refrigerante de guaraná garrafa de 2 litros.", "12.00", "🥤"),
    ("Suco de Laranja 500ml", "Suco natural de laranja, feito na hora.", "10.00", "🍊"),
    ("Água Mineral 500ml", "Água mineral sem gás.", "4.00", "💧"),
    ("Coca-Cola Lata 350ml", "Refrigerante Coca-Cola lata.", "6.00", "🥤"),
]
ACOMPANHAMENTOS = [
    ("Batata Frita", "Porção de batata frita crocante com sal.", "22.00", "🍟"),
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


class Command(BaseCommand):
    help = "Cria cardápio, cupons, usuários de demonstração e pedidos de exemplo."

    def handle(self, *args, **options):
        cat_pizzas, _ = Categoria.objects.get_or_create(nome="Pizzas", defaults={"ordem": 1})
        cat_bebidas, _ = Categoria.objects.get_or_create(nome="Bebidas", defaults={"ordem": 2})
        cat_acomp, _ = Categoria.objects.get_or_create(nome="Acompanhamentos", defaults={"ordem": 3})

        for nome, desc, preco, promo, destaque in PIZZAS:
            Produto.objects.update_or_create(
                nome=nome, defaults={
                    "categoria": cat_pizzas, "tipo": Produto.Tipo.PIZZA, "descricao": desc,
                    "preco": Decimal(preco),
                    "preco_promocional": Decimal(promo) if promo else None,
                    "ativo": True, "destaque": destaque, "emoji": "🍕",
                })
        for nome, desc, preco, emoji in BEBIDAS:
            Produto.objects.update_or_create(
                nome=nome, defaults={
                    "categoria": cat_bebidas, "tipo": Produto.Tipo.BEBIDA, "descricao": desc,
                    "preco": Decimal(preco), "ativo": True, "emoji": emoji,
                })
        for nome, desc, preco, emoji in ACOMPANHAMENTOS:
            Produto.objects.update_or_create(
                nome=nome, defaults={
                    "categoria": cat_acomp, "tipo": Produto.Tipo.ACOMPANHAMENTO,
                    "descricao": desc, "preco": Decimal(preco), "ativo": True, "emoji": emoji,
                })
        for nome, preco in BORDAS:
            Borda.objects.update_or_create(nome=nome, defaults={"preco": Decimal(preco), "ativo": True})
        for nome, preco in ADICIONAIS:
            Adicional.objects.update_or_create(nome=nome, defaults={"preco": Decimal(preco), "ativo": True})
        for codigo, percentual in CUPONS:
            Cupom.objects.update_or_create(
                codigo=codigo, defaults={"percentual": percentual, "ativo": True})

        # Usuários de demonstração (APENAS para uso local — troque as senhas).
        grupo_cozinha, _ = Group.objects.get_or_create(name="Cozinha")
        admin, criado = User.objects.get_or_create(
            username="admin", defaults={"first_name": "Administrador", "email": "admin@meupedido.local"})
        admin.is_staff = admin.is_superuser = True
        if criado:
            admin.set_password("admin123")
        admin.save()

        cozinha, criado = User.objects.get_or_create(
            username="cozinha", defaults={"first_name": "Equipe da Cozinha"})
        if criado:
            cozinha.set_password("cozinha123")
        cozinha.save()
        cozinha.groups.add(grupo_cozinha)

        cliente, criado = User.objects.get_or_create(
            username="cliente",
            defaults={"first_name": "Cliente Demonstração", "email": "cliente@meupedido.local"})
        if criado:
            cliente.set_password("cliente123")
        cliente.save()
        PerfilCliente.objects.update_or_create(usuario=cliente, defaults={
            "telefone": "(86) 99999-0000", "rua": "Rua das Flores", "numero": "123",
            "bairro": "Centro", "cidade": "Pedro II", "cep": "64255-000",
            "referencia": "Perto da praça",
        })

        if Pedido.objects.exists():
            self.stdout.write(self.style.SUCCESS(
                "Seed concluído (pedidos de exemplo já existiam, não foram duplicados)."))
            self._logins()
            return

        agora = timezone.now()
        exemplos = [
            # (status, modalidade, dias atrás, [(produto, tamanho, borda, qtd)], pagamento)
            ("recebido", "entrega", 0, [("Calabresa", "G", "Catupiry", 1), ("Coca-Cola 2L", "", "", 1)], "pix"),
            ("em_preparacao", "entrega", 0, [("Frango com Catupiry", "M", "Cheddar", 1)], "cartao"),
            ("pronto", "retirada", 0, [("Portuguesa", "M", "", 1), ("Batata Frita", "", "", 1)], "dinheiro"),
            ("saiu_para_entrega", "entrega", 0, [("Pepperoni", "G", "", 1), ("Guaraná Antarctica 2L", "", "", 1)], "pix"),
            ("entregue", "entrega", 1, [("Muçarela", "M", "Catupiry", 2)], "pix"),
            ("entregue", "entrega", 3, [("Quatro Queijos", "G", "", 1), ("Pão de Alho", "", "", 1)], "cartao"),
            ("entregue", "retirada", 6, [("Marguerita", "P", "", 1)], "dinheiro"),
            ("entregue", "entrega", 12, [("Calabresa", "M", "", 1), ("Coca-Cola Lata 350ml", "", "", 2)], "pix"),
            ("entregue", "entrega", 20, [("Vegetariana", "M", "Cream Cheese", 1)], "cartao"),
        ]
        for status, modalidade, dias, itens, pagamento in exemplos:
            subtotal = Decimal("0.00")
            linhas = []
            for nome, tamanho, borda_nome, qtd in itens:
                produto = Produto.objects.get(nome=nome)
                borda = Borda.objects.filter(nome=borda_nome).first() if borda_nome else None
                unitario = produto.preco_por_tamanho(tamanho or "M") if produto.tipo == "pizza" \
                    else produto.preco_atual
                if borda:
                    unitario += borda.preco
                subtotal += unitario * qtd
                linhas.append((produto, tamanho, borda_nome, qtd, unitario))
            taxa = Decimal("7.00") if modalidade == "entrega" else Decimal("0.00")
            pedido = Pedido.objects.create(
                cliente=cliente, status=status, modalidade=modalidade,
                endereco_entrega="Rua das Flores, 123 — Centro, Pedro II" if modalidade == "entrega" else "",
                telefone="(86) 99999-0000", forma_pagamento=pagamento,
                subtotal=subtotal, desconto=Decimal("0.00"), taxa_entrega=taxa,
                total=subtotal + taxa, criado_em=agora - timedelta(days=dias, hours=2),
            )
            for produto, tamanho, borda_nome, qtd, unitario in linhas:
                ItemPedido.objects.create(
                    pedido=pedido, produto=produto, nome=produto.nome, tipo=produto.tipo,
                    tamanho=tamanho, borda=borda_nome, preco_unitario=unitario, quantidade=qtd)

        self.stdout.write(self.style.SUCCESS(
            f"Seed concluído: {Produto.objects.count()} produtos, {Cupom.objects.count()} cupons, "
            f"{Pedido.objects.count()} pedidos de exemplo."))
        self._logins()

    def _logins(self):
        self.stdout.write(
            "Logins de demonstração (só para uso local):\n"
            "  admin   / admin123    (painel administrativo)\n"
            "  cozinha / cozinha123  (área da cozinha)\n"
            "  cliente / cliente123  (cliente com pedidos de exemplo)")
