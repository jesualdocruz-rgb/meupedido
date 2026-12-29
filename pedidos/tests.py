"""Testes automatizados do Meu Pedido. Rode com: python manage.py test"""
from decimal import Decimal

from django.contrib.auth.models import Group, User
from django.test import TestCase
from django.urls import reverse

from .models import Adicional, Borda, Cupom, Pedido, Produto


class BaseTest(TestCase):
    def setUp(self):
        self.pizza = Produto.objects.create(
            nome="Calabresa", tipo="pizza", preco=Decimal("40.00"), ativo=True)
        self.bebida = Produto.objects.create(
            nome="Coca-Cola 2L", tipo="bebida", preco=Decimal("14.00"), ativo=True)
        self.borda = Borda.objects.create(nome="Catupiry", preco=Decimal("8.00"))
        self.adicional = Adicional.objects.create(nome="Bacon", preco=Decimal("5.00"))
        self.cupom = Cupom.objects.create(codigo="BEMVINDO10", percentual=10, ativo=True)
        self.cliente = User.objects.create_user(
            "cliente", password="senha-teste-123", first_name="Cliente")
        self.outro = User.objects.create_user("outro", password="senha-teste-123")
        self.admin = User.objects.create_user(
            "admin", password="senha-teste-123", is_staff=True, is_superuser=True)
        grupo = Group.objects.create(name="Cozinha")
        self.cozinha = User.objects.create_user("cozinha", password="senha-teste-123")
        self.cozinha.groups.add(grupo)


class CardapioECadastroTest(BaseTest):
    def test_home_e_cardapio_abrem(self):
        self.assertEqual(self.client.get(reverse("home")).status_code, 200)
        resposta = self.client.get(reverse("cardapio"))
        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, "Calabresa")

    def test_busca_no_cardapio(self):
        resposta = self.client.get(reverse("cardapio"), {"q": "coca"})
        self.assertContains(resposta, "Coca-Cola")
        self.assertNotContains(resposta, "Calabresa")

    def test_cadastro_e_login(self):
        resposta = self.client.post(reverse("cadastro"), {
            "first_name": "Maria Silva", "username": "maria",
            "email": "maria@exemplo.com", "telefone": "(86) 98888-7777",
            "password1": "senha-forte-456", "password2": "senha-forte-456",
        })
        self.assertRedirects(resposta, reverse("home"))
        self.assertTrue(User.objects.filter(username="maria").exists())
        self.client.logout()
        resposta = self.client.post(reverse("login"),
                                    {"username": "maria", "password": "senha-forte-456"})
        self.assertRedirects(resposta, reverse("home"))


class CarrinhoTest(BaseTest):
    def test_pizza_com_tamanho_borda_e_adicional_calcula_preco(self):
        # G = 40 * 1.40 = 56,00; + borda 8,00 + adicional 5,00 = 69,00
        self.client.post(reverse("carrinho_adicionar", args=[self.pizza.pk]), {
            "quantidade": 1, "tamanho": "G",
            "borda": self.borda.pk, "adicionais": [self.adicional.pk],
        })
        resposta = self.client.get(reverse("carrinho"))
        self.assertContains(resposta, "69,00")
        self.assertContains(resposta, "76,00")  # total com taxa de entrega de 7,00

    def test_cupom_aplica_desconto(self):
        self.client.post(reverse("carrinho_adicionar", args=[self.pizza.pk]),
                         {"quantidade": 1, "tamanho": "M"})
        self.client.post(reverse("cupom_aplicar"), {"codigo": "BEMVINDO10"})
        resposta = self.client.get(reverse("carrinho"))
        self.assertContains(resposta, "4,00")   # 10% de 40,00
        self.assertContains(resposta, "43,00")  # 40 - 4 + 7 de entrega

    def test_cupom_invalido_nao_aplica(self):
        self.client.post(reverse("carrinho_adicionar", args=[self.pizza.pk]),
                         {"quantidade": 1, "tamanho": "M"})
        self.client.post(reverse("cupom_aplicar"), {"codigo": "NAOEXISTE"})
        self.assertNotIn("cupom", self.client.session)


class CheckoutEPedidosTest(BaseTest):
    def _pedido_via_checkout(self):
        self.client.force_login(self.cliente)
        self.client.post(reverse("carrinho_adicionar", args=[self.pizza.pk]),
                         {"quantidade": 2, "tamanho": "M", "borda": self.borda.pk})
        return self.client.post(reverse("checkout"), {
            "modalidade": "entrega", "endereco": "Rua A, 10 — Centro",
            "telefone": "(86) 99999-0000", "forma_pagamento": "pix",
        })

    def test_checkout_entrega_cria_pedido_com_snapshot(self):
        resposta = self._pedido_via_checkout()
        pedido = Pedido.objects.get(cliente=self.cliente)
        self.assertRedirects(resposta, reverse("pedido_detalhe", args=[pedido.pk]))
        self.assertEqual(pedido.status, "recebido")
        self.assertEqual(pedido.subtotal, Decimal("96.00"))   # 2 x (40 + 8)
        self.assertEqual(pedido.taxa_entrega, Decimal("7.00"))
        self.assertEqual(pedido.total, Decimal("103.00"))
        item = pedido.itens.get()
        self.assertEqual(item.nome, "Calabresa")
        self.assertEqual(item.borda, "Catupiry")
        self.assertEqual(item.preco_unitario, Decimal("48.00"))

    def test_checkout_retirada_sem_taxa_e_sem_endereco(self):
        self.client.force_login(self.cliente)
        self.client.post(reverse("carrinho_adicionar", args=[self.bebida.pk]),
                         {"quantidade": 1})
        self.client.post(reverse("checkout"), {
            "modalidade": "retirada", "endereco": "", "forma_pagamento": "dinheiro",
            "troco_para": "20,00",
        })
        pedido = Pedido.objects.get(cliente=self.cliente)
        self.assertEqual(pedido.taxa_entrega, Decimal("0.00"))
        self.assertEqual(pedido.total, Decimal("14.00"))
        self.assertEqual(pedido.troco_para, Decimal("20.00"))

    def test_cliente_nao_acessa_pedido_de_outro(self):
        self._pedido_via_checkout()
        pedido = Pedido.objects.get(cliente=self.cliente)
        self.client.force_login(self.outro)
        self.assertEqual(
            self.client.get(reverse("pedido_detalhe", args=[pedido.pk])).status_code, 404)
        self.assertEqual(
            self.client.get(reverse("pedido_status_json", args=[pedido.pk])).status_code, 404)

    def test_status_json_do_dono(self):
        self._pedido_via_checkout()
        pedido = Pedido.objects.get(cliente=self.cliente)
        resposta = self.client.get(reverse("pedido_status_json", args=[pedido.pk]))
        self.assertEqual(resposta.json()["status"], "recebido")


class CozinhaEAdminTest(BaseTest):
    def setUp(self):
        super().setUp()
        self.pedido = Pedido.objects.create(
            cliente=self.cliente, status="recebido", modalidade="entrega",
            endereco_entrega="Rua A, 10", total=Decimal("50.00"))

    def test_cozinha_avanca_status_na_ordem(self):
        self.client.force_login(self.cozinha)
        for esperado in ["em_preparacao", "pronto", "saiu_para_entrega", "entregue"]:
            self.client.post(reverse("cozinha_avancar", args=[self.pedido.pk]))
            self.pedido.refresh_from_db()
            self.assertEqual(self.pedido.status, esperado)

    def test_retirada_pronto_vai_direto_para_entregue(self):
        self.pedido.modalidade = "retirada"
        self.pedido.status = "pronto"
        self.pedido.save()
        self.client.force_login(self.cozinha)
        self.client.post(reverse("cozinha_avancar", args=[self.pedido.pk]))
        self.pedido.refresh_from_db()
        self.assertEqual(self.pedido.status, "entregue")

    def test_cliente_comum_nao_acessa_cozinha_nem_painel(self):
        self.client.force_login(self.cliente)
        for nome in ["cozinha", "admin_dashboard", "admin_relatorios", "admin_pedidos"]:
            resposta = self.client.get(reverse(nome))
            self.assertEqual(resposta.status_code, 302, nome)  # redireciona p/ login

    def test_admin_acessa_dashboard_relatorios_e_crud(self):
        self.client.force_login(self.admin)
        for nome in ["admin_dashboard", "admin_relatorios", "admin_pedidos",
                     "admin_clientes", "admin_entregas"]:
            self.assertEqual(self.client.get(reverse(nome)).status_code, 200, nome)
        self.assertEqual(
            self.client.get(reverse("admin_crud_lista", args=["produtos"])).status_code, 200)
        # Criar produto pelo painel
        self.client.post(reverse("admin_crud_novo", args=["produtos"]), {
            "nome": "Pizza Nova", "tipo": "pizza", "descricao": "Teste",
            "preco": "42.00", "ativo": "on", "emoji": "🍕",
        })
        self.assertTrue(Produto.objects.filter(nome="Pizza Nova").exists())
