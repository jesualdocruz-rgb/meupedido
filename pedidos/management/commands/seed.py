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
    Adicional, Borda, Categoria, ContaMesa, Cupom, ItemPedido, Mesa, Pedido,
    PerfilCliente, PerfilFuncionario, Produto,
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
        grupos = {nome: Group.objects.get_or_create(name=nome)[0]
                  for nome in ("Administrador", "Garçom", "Cozinha", "Caixa")}

        def funcionario(username, nome, senha, cargo, grupo, staff=False):
            usuario, criado = User.objects.get_or_create(
                username=username, defaults={"first_name": nome})
            if criado:
                usuario.set_password(senha)
            usuario.first_name = usuario.first_name or nome
            usuario.is_active = True
            if staff:
                usuario.is_staff = usuario.is_superuser = True
            usuario.save()
            usuario.groups.set([grupos[grupo]])
            PerfilFuncionario.objects.update_or_create(
                usuario=usuario, defaults={"cargo": cargo})
            return usuario

        admin = funcionario("admin", "Administrador", "admin123",
                            "administrador", "Administrador", staff=True)
        admin.email = admin.email or "admin@meupedido.local"
        admin.save(update_fields=["email"])
        cozinha = funcionario("cozinha", "Equipe da Cozinha", "cozinha123",
                              "cozinha", "Cozinha")
        garcom = funcionario("garcom", "Carlos Garçom", "garcom123", "garcom", "Garçom")
        caixa = funcionario("caixa", "Paula Caixa", "caixa123", "caixa", "Caixa")

        # Mesas do salão (12 mesas).
        mesas = {}
        for numero in range(1, 13):
            mesas[numero], _ = Mesa.objects.get_or_create(
                numero=numero,
                defaults={"capacidade": 6 if numero in (3, 7, 10) else 4, "ativa": True})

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

        agora = timezone.now()
        if not Pedido.objects.filter(origem__in=["entrega", "retirada"]).exists():
            self._pedidos_delivery_exemplo(cliente, agora)
        if not ContaMesa.objects.exists():
            self._salao_exemplo(mesas, garcom, agora)

        self.stdout.write(self.style.SUCCESS(
            f"Seed concluído: {Produto.objects.count()} produtos, {Cupom.objects.count()} cupons, "
            f"{Mesa.objects.count()} mesas, {Pedido.objects.count()} pedidos, "
            f"{ContaMesa.objects.count()} contas de mesa (exemplos não são duplicados)."))
        self._logins()

    def _pedido_com_itens(self, itens, **campos):
        """Cria pedido + itens calculando o preço no servidor (como no site)."""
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
            [("Portuguesa", "G", "", 1), ("Batata Frita", "", "", 1),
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
            ("pronto", "retirada", 0, [("Portuguesa", "M", "", 1), ("Batata Frita", "", "", 1)], "dinheiro"),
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
