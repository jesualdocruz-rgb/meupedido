"""Testes automatizados do Meu Pedido. Rode com: python manage.py test"""
from decimal import Decimal

from django.contrib.auth.models import Group, User
from django.test import TestCase
from django.urls import reverse

from .models import (Adicional, Borda, ConfiguracaoPizzaria, ContaMesa, Cupom,
                     Mesa, Pedido, Produto)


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
            "preco": "42.00", "preco_p": "32.00", "preco_m": "42.00",
            "preco_g": "58.00", "ativo": "on", "emoji": "🍕",
        })
        self.assertTrue(Produto.objects.filter(nome="Pizza Nova").exists())


class SalaoMesasTest(BaseTest):
    """Garçom, mesas, conta, impressão e funcionários."""

    def setUp(self):
        super().setUp()
        from .models import ContaMesa, Mesa, PerfilFuncionario
        self.ContaMesa = ContaMesa
        grupo_garcom = Group.objects.create(name="Garçom")
        grupo_caixa = Group.objects.create(name="Caixa")
        Group.objects.create(name="Administrador")
        self.garcom = User.objects.create_user(
            "garcom", password="senha-teste-123", first_name="Carlos Garçom")
        self.garcom.groups.add(grupo_garcom)
        PerfilFuncionario.objects.create(usuario=self.garcom, cargo="garcom")
        self.caixa = User.objects.create_user(
            "caixa", password="senha-teste-123", first_name="Paula Caixa")
        self.caixa.groups.add(grupo_caixa)
        PerfilFuncionario.objects.create(usuario=self.caixa, cargo="caixa")
        self.mesas = [Mesa.objects.create(numero=n) for n in range(1, 13)]

    def _abrir_mesa(self, numero=1):
        self.client.force_login(self.garcom)
        resposta = self.client.post(reverse("mesa_detalhe", args=[self.mesas[numero - 1].pk]),
                                    {"cliente_nome": "Família Teste", "numero_pessoas": 4,
                                     "garcom": self.garcom.pk})
        conta = self.ContaMesa.objects.get(mesa__numero=numero, status="aberta")
        self.assertRedirects(resposta, reverse("conta_detalhe", args=[conta.pk]))
        return conta

    def _lancar_pizza(self, conta):
        # Pizza G: 40*1.40=56 + borda 8 + adicional 5 = 69,00
        self.client.post(reverse("conta_lancar", args=[conta.pk]), {
            "acao": "adicionar", "produto": self.pizza.pk, "quantidade": 1,
            "tamanho": "G", "borda": self.borda.pk,
            "adicionais": [self.adicional.pk], "observacao": "sem cebola"})
        return self.client.post(reverse("conta_lancar", args=[conta.pk]),
                                {"acao": "enviar", "observacao_pedido": "aniversário"})

    def test_garcom_abre_mesa_lanca_pedido_e_cozinha_ve(self):
        conta = self._abrir_mesa()
        resposta = self._lancar_pizza(conta)
        pedido = Pedido.objects.get(conta=conta)
        self.assertRedirects(resposta, reverse("conta_detalhe", args=[conta.pk])
                             + f"?imprimir={pedido.pk}")
        self.assertEqual(pedido.origem, "salao")
        self.assertEqual(pedido.rotulo_origem, "Salão · Mesa 1")
        self.assertEqual(pedido.garcom, self.garcom)
        self.assertIsNone(pedido.cliente)
        self.assertEqual(pedido.total, Decimal("69.00"))
        self.assertEqual(conta.subtotal, Decimal("69.00"))
        # Cozinha vê o pedido identificado com a mesa e o garçom.
        self.client.force_login(self.cozinha)
        resposta = self.client.get(reverse("cozinha"))
        self.assertContains(resposta, "Salão · Mesa 1")
        self.assertContains(resposta, "Carlos Garçom")
        # Fluxo do salão: recebido -> preparação -> pronto -> entregue (servido).
        for esperado in ["em_preparacao", "pronto", "entregue"]:
            self.client.post(reverse("cozinha_avancar", args=[pedido.pk]))
            pedido.refresh_from_db()
            self.assertEqual(pedido.status, esperado)
        self.assertEqual(pedido.status_rotulo, "Servido na mesa (Concluído)")

    def test_fechar_mesa_com_taxa_desconto_e_troco(self):
        conta = self._abrir_mesa()
        self._lancar_pizza(conta)  # subtotal 69,00
        self.client.post(reverse("conta_solicitar", args=[conta.pk]))
        conta.refresh_from_db()
        self.assertEqual(conta.status, "aguardando_conta")
        # Dinheiro insuficiente não fecha.
        resposta = self.client.post(reverse("conta_fechar", args=[conta.pk]), {
            "incluir_taxa": "on", "desconto": "0", "forma_pagamento": "dinheiro",
            "valor_recebido": "50"})
        self.assertEqual(resposta.status_code, 200)
        conta.refresh_from_db()
        self.assertTrue(conta.esta_aberta)
        # 69 + 10% (6,90) - desconto 5,90 = 70,00; pagou 100 -> troco 30.
        self.client.post(reverse("conta_fechar", args=[conta.pk]), {
            "incluir_taxa": "on", "desconto": "5.90", "forma_pagamento": "dinheiro",
            "valor_recebido": "100"})
        conta.refresh_from_db()
        self.assertEqual(conta.status, "fechada")
        self.assertEqual(conta.total, Decimal("70.00"))
        self.assertEqual(conta.troco, Decimal("30.00"))
        self.assertIsNotNone(conta.fechada_em)
        # Mesa liberada: abrir de novo cria outra conta.
        self.assertIsNone(self.mesas[0].conta_aberta)

    def test_fechar_sem_taxa_e_desconto_limitado_ao_subtotal(self):
        conta = self._abrir_mesa(2)
        self._lancar_pizza(conta)
        subtotal, taxa, desconto, total = conta.calcular(incluir_taxa=False,
                                                         desconto=Decimal("999"))
        self.assertEqual((subtotal, taxa, desconto, total),
                         (Decimal("69.00"), Decimal("0.00"),
                          Decimal("69.00"), Decimal("0.00")))

    def test_permissoes_do_salao_e_painel(self):
        for usuario, salao, painel, funcs in [
                (self.cliente, 302, 302, 302),
                (self.garcom, 200, 302, 302),
                (self.cozinha, 302, 302, 302),
                (self.caixa, 200, 200, 302),
                (self.admin, 200, 200, 200)]:
            self.client.force_login(usuario)
            self.assertEqual(self.client.get(reverse("salao_mesas")).status_code, salao,
                             usuario.username)
            self.assertEqual(self.client.get(reverse("admin_dashboard")).status_code, painel,
                             usuario.username)
            self.assertEqual(self.client.get(reverse("admin_funcionarios")).status_code, funcs,
                             usuario.username)
            self.assertEqual(self.client.get(reverse("admin_mesas")).status_code, painel,
                             usuario.username)

    def test_login_redireciona_por_cargo(self):
        casos = [("garcom", "salao_mesas"), ("caixa", "admin_dashboard"),
                 ("cozinha", "cozinha"), ("admin", "admin_dashboard"),
                 ("cliente", "home")]
        for username, destino in casos:
            self.client.logout()
            resposta = self.client.post(reverse("login"),
                                        {"username": username, "password": "senha-teste-123"})
            self.assertRedirects(resposta, reverse(destino), msg_prefix=username)

    def test_admin_cadastra_funcionario_que_entra_e_desativado_nao(self):
        self.client.force_login(self.admin)
        resposta = self.client.post(reverse("admin_funcionario_novo"), {
            "nome": "Novo Garçom", "username": "novogarcom", "email": "",
            "telefone": "(86) 98888-1111", "cargo": "garcom",
            "senha": "senha-nova-123", "ativo": "on"})
        self.assertRedirects(resposta, reverse("admin_funcionarios"))
        novo = User.objects.get(username="novogarcom")
        self.assertTrue(novo.groups.filter(name="Garçom").exists())
        self.client.logout()
        resposta = self.client.post(reverse("login"),
                                    {"username": "novogarcom", "password": "senha-nova-123"})
        self.assertRedirects(resposta, reverse("salao_mesas"))
        # Usuário duplicado é barrado.
        self.client.force_login(self.admin)
        resposta = self.client.post(reverse("admin_funcionario_novo"), {
            "nome": "Cópia", "username": "novogarcom", "cargo": "caixa",
            "senha": "senha-nova-123", "ativo": "on"})
        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, "Já existe um usuário")
        # Desativado não entra; admin não desativa a si mesmo.
        self.client.post(reverse("admin_funcionario_alternar", args=[novo.pk]))
        self.client.logout()
        resposta = self.client.post(reverse("login"),
                                    {"username": "novogarcom", "password": "senha-nova-123"})
        self.assertEqual(resposta.status_code, 200)  # continua na tela de login
        self.client.force_login(self.admin)
        self.client.post(reverse("admin_funcionario_alternar", args=[self.admin.pk]))
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.is_active)

    def test_impressao_comanda_e_conta(self):
        conta = self._abrir_mesa()
        self._lancar_pizza(conta)
        pedido = Pedido.objects.get(conta=conta)
        self.client.force_login(self.cozinha)
        resposta = self.client.get(reverse("imprimir_comanda", args=[pedido.pk]))
        self.assertContains(resposta, "COMANDA DA COZINHA")
        self.assertContains(resposta, "SALÃO · MESA 1")
        self.assertContains(resposta, "CALABRESA")
        self.assertContains(resposta, "sem cebola")
        self.assertContains(resposta, "Carlos Garçom")
        # Cliente comum não imprime comanda nem conta.
        self.client.force_login(self.cliente)
        self.assertEqual(self.client.get(
            reverse("imprimir_comanda", args=[pedido.pk])).status_code, 302)
        self.assertEqual(self.client.get(
            reverse("imprimir_conta", args=[conta.pk])).status_code, 302)
        # Conta impressa com taxa de 10%: 69 + 6,90 = 75,90.
        self.client.force_login(self.garcom)
        resposta = self.client.get(reverse("imprimir_conta", args=[conta.pk]))
        self.assertContains(resposta, "MESA 1")
        self.assertContains(resposta, "Família Teste")
        self.assertContains(resposta, "75,90")
        # Conta fechada pode ser reimpressa com pagamento e troco.
        self.client.post(reverse("conta_fechar", args=[conta.pk]), {
            "incluir_taxa": "on", "desconto": "0", "forma_pagamento": "dinheiro",
            "valor_recebido": "100"})
        resposta = self.client.get(reverse("imprimir_conta", args=[conta.pk]))
        self.assertContains(resposta, "CONTA PAGA")
        self.assertContains(resposta, "24,10")  # troco de 100 - 75,90

    def test_relatorios_sem_dupla_contagem_do_salao(self):
        from .views import _faturamento
        from django.utils import timezone
        from datetime import timedelta
        conta = self._abrir_mesa()
        self._lancar_pizza(conta)  # pedido do salão de 69,00
        self.client.post(reverse("conta_fechar", args=[conta.pk]), {
            "desconto": "0", "forma_pagamento": "pix"})  # sem taxa: total 69,00
        Pedido.objects.create(cliente=self.cliente, origem="entrega",
                              modalidade="entrega", status="entregue",
                              total=Decimal("50.00"))
        inicio = timezone.now() - timedelta(days=1)
        dados = _faturamento(inicio)
        # 69 (conta fechada) + 50 (delivery) = 119; o pedido da mesa não duplica.
        self.assertEqual(dados["valor"], Decimal("119.00"))
        self.assertEqual(dados["valor_salao"], Decimal("69.00"))
        self.assertEqual(dados["qtd"], 2)


class TamanhosPIconesTest(BaseTest):
    """Tamanhos P/M/G de pizzas e batatas, edição de preços e ícones de mesa."""

    def setUp(self):
        super().setUp()
        from .models import ContaMesa, Mesa, PerfilFuncionario
        self.ContaMesa = ContaMesa
        self.batata = Produto.objects.create(
            nome="Batata Frita", tipo="batata", preco=Decimal("22.00"),
            preco_p=Decimal("16.00"), preco_m=Decimal("22.00"),
            preco_g=Decimal("29.00"), ativo=True, emoji="🍟")
        grupo_garcom = Group.objects.create(name="Garçom")
        self.garcom = User.objects.create_user(
            "garcom", password="garcom123", first_name="Carlos Garçom")
        self.garcom.groups.add(grupo_garcom)
        PerfilFuncionario.objects.create(usuario=self.garcom, cargo="garcom")
        self.mesas = [Mesa.objects.create(numero=n) for n in range(1, 13)]

    def test_batata_g_no_carrinho_sem_borda(self):
        # Batata G = 29,00; borda enviada por engano é ignorada.
        self.client.post(reverse("carrinho_adicionar", args=[self.batata.pk]), {
            "quantidade": 1, "tamanho": "G", "borda": self.borda.pk,
            "adicionais": [self.adicional.pk]})
        resposta = self.client.get(reverse("carrinho"))
        self.assertContains(resposta, "Tamanho G")
        self.assertContains(resposta, "29,00")
        self.assertNotContains(resposta, "Catupiry")

    def test_batata_tamanho_invalido_vira_m(self):
        self.client.post(reverse("carrinho_adicionar", args=[self.batata.pk]),
                         {"quantidade": 1, "tamanho": "X"})
        resposta = self.client.get(reverse("carrinho"))
        self.assertContains(resposta, "Tamanho M")
        self.assertContains(resposta, "22,00")

    def test_pizza_usa_preco_proprio_de_cada_tamanho(self):
        self.pizza.preco_p = Decimal("31.00")
        self.pizza.preco_m = Decimal("41.00")
        self.pizza.preco_g = Decimal("59.00")
        self.pizza.save()
        self.client.post(reverse("carrinho_adicionar", args=[self.pizza.pk]),
                         {"quantidade": 1, "tamanho": "P"})
        resposta = self.client.get(reverse("carrinho"))
        self.assertContains(resposta, "31,00")  # não é 75% de 40
        # Cardápio mostra os três preços.
        resposta = self.client.get(reverse("cardapio"))
        self.assertContains(resposta, "59,00")
        self.assertContains(resposta, "29,00")  # batata G

    def test_admin_edita_precos_pmg_e_vale_no_pedido(self):
        self.client.force_login(self.admin)
        resposta = self.client.post(
            reverse("admin_crud_editar", args=["produtos", self.batata.pk]), {
                "nome": "Batata Frita", "tipo": "batata", "descricao": "Crocante",
                "preco": "24.00", "preco_p": "18.00", "preco_m": "24.00",
                "preco_g": "32.00", "ativo": "on", "emoji": "🍟"})
        self.assertRedirects(resposta, reverse("admin_crud_lista", args=["produtos"]))
        self.batata.refresh_from_db()
        self.assertEqual(
            (self.batata.preco_p, self.batata.preco_m, self.batata.preco_g),
            (Decimal("18.00"), Decimal("24.00"), Decimal("32.00")))
        # Lista do painel mostra os três preços.
        resposta = self.client.get(reverse("admin_crud_lista", args=["produtos"]))
        self.assertContains(resposta, "P R$ 18,00")
        self.assertContains(resposta, "G R$ 32,00")
        # Novo pedido do cliente já usa o preço editado.
        self.client.logout()
        self.client.post(reverse("carrinho_adicionar", args=[self.batata.pk]),
                         {"quantidade": 1, "tamanho": "G"})
        self.assertContains(self.client.get(reverse("carrinho")), "32,00")

    def test_admin_nao_cadastra_batata_sem_preco_de_tamanho(self):
        self.client.force_login(self.admin)
        self.client.post(reverse("admin_crud_novo", args=["produtos"]), {
            "nome": "Batata Rústica", "tipo": "batata", "descricao": "Teste",
            "preco_p": "15.00", "preco_m": "20.00",  # falta o G
            "ativo": "on", "emoji": "🍟"})
        self.assertFalse(Produto.objects.filter(nome="Batata Rústica").exists())
        self.client.post(reverse("admin_crud_novo", args=["produtos"]), {
            "nome": "Batata Rústica", "tipo": "batata", "descricao": "Teste",
            "preco_p": "15.00", "preco_m": "20.00", "preco_g": "27.00",
            "ativo": "on", "emoji": "🍟"})
        produto = Produto.objects.get(nome="Batata Rústica")
        self.assertTrue(produto.tem_tamanhos)
        self.assertEqual(produto.preco_por_tamanho("G"), Decimal("27.00"))

    def test_garcom_lanca_batata_m_na_mesa_e_cozinha_ve_tamanho(self):
        self.client.force_login(self.garcom)
        self.client.post(reverse("mesa_detalhe", args=[self.mesas[0].pk]),
                         {"cliente_nome": "Família Teste", "numero_pessoas": 3,
                          "garcom": self.garcom.pk})
        conta = self.ContaMesa.objects.get(mesa__numero=1, status="aberta")
        self.client.post(reverse("conta_lancar", args=[conta.pk]), {
            "acao": "adicionar", "produto": self.batata.pk, "quantidade": 2,
            "tamanho": "M", "borda": self.borda.pk, "observacao": "bem crocante"})
        self.client.post(reverse("conta_lancar", args=[conta.pk]), {"acao": "enviar"})
        pedido = Pedido.objects.get(conta=conta)
        item = pedido.itens.get()
        self.assertEqual(item.tamanho, "M")
        self.assertEqual(item.borda, "")  # batata não tem borda
        self.assertEqual(pedido.total, Decimal("44.00"))  # 2 x 22,00
        self.client.force_login(self.cozinha)
        resposta = self.client.get(reverse("cozinha"))
        self.assertContains(resposta, "Batata Frita")
        self.assertContains(resposta, "Tamanho M")
        resposta = self.client.get(reverse("imprimir_comanda", args=[pedido.pk]))
        self.assertContains(resposta, "BATATA FRITA")
        self.assertContains(resposta, "BATATA FRITA (M)")

    def test_salao_mostra_icone_verde_livre_e_vermelho_ocupada(self):
        self.ContaMesa.objects.create(
            mesa=self.mesas[1], cliente_nome="Casal", numero_pessoas=2,
            garcom=self.garcom, status="aberta")
        self.client.force_login(self.garcom)
        resposta = self.client.get(reverse("salao_mesas"))
        self.assertContains(resposta, "mesa-icone-livre")
        self.assertContains(resposta, "mesa-icone-ocupada")
        self.assertContains(resposta, "<svg")
        self.assertContains(resposta, "Verde: mesa livre")
        self.assertContains(resposta, "Vermelha: mesa ocupada")
        # Painel também mostra os ícones.
        self.client.force_login(self.admin)
        resposta = self.client.get(reverse("admin_mesas"))
        self.assertContains(resposta, "mesa-icone-ocupada")

    def test_permissoes_intactas(self):
        self.client.force_login(self.cliente)
        self.assertEqual(self.client.get(reverse("salao_mesas")).status_code, 302)
        self.client.force_login(self.garcom)
        self.assertEqual(
            self.client.get(reverse("admin_crud_lista", args=["produtos"])).status_code,
            302)


from django.test import override_settings


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class ImagensProdutosTest(BaseTest):
    """Foto de exemplo em cada item do cardápio, com fallback genérico."""

    def setUp(self):
        super().setUp()
        from django.core.management import call_command
        call_command("seed", verbosity=0)

    def test_seed_20_produtos_com_imagem_existente(self):
        from django.contrib.staticfiles import finders
        produtos = Produto.objects.all()
        self.assertEqual(produtos.count(), 20)
        for produto in produtos:
            self.assertTrue(produto.imagem, produto.nome)
            # .svg texto (sobe ao GitHub) com a foto embutida em base64.
            self.assertTrue(produto.imagem.endswith(".svg"), produto.nome)
            caminho = finders.find(produto.imagem_arquivo)
            self.assertTrue(
                caminho,
                f"{produto.nome}: {produto.imagem_arquivo} não encontrado")
            with open(caminho, encoding="utf-8") as arquivo:
                self.assertIn("data:image/", arquivo.read())

    def test_cardapio_home_e_produto_renderizam_imagens(self):
        resposta = self.client.get(reverse("cardapio"))
        self.assertContains(resposta, "pedidos/imagens/pizza-calabresa.svg")
        self.assertContains(resposta, "pedidos/imagens/batata-frita.svg")
        self.assertContains(resposta, 'alt="Foto de Calabresa"')
        resposta = self.client.get(reverse("home"))
        self.assertContains(resposta, "<img")
        self.assertContains(resposta, "pedidos/imagens/")
        calabresa = Produto.objects.get(nome="Calabresa")
        resposta = self.client.get(reverse("produto_detalhe", args=[calabresa.pk]))
        self.assertContains(resposta, "foto-produto-grande")
        self.assertContains(resposta, "pizza-calabresa.svg")

    def test_salao_e_painel_renderizam_imagens(self):
        from .models import ContaMesa, Mesa, PerfilFuncionario
        grupo, _ = Group.objects.get_or_create(name="Garçom")
        garcom = User.objects.create_user("garcom-img", password="x")
        garcom.groups.add(grupo)
        PerfilFuncionario.objects.create(usuario=garcom, cargo="garcom")
        mesa = Mesa.objects.get(numero=1)
        conta = ContaMesa.objects.create(
            mesa=mesa, cliente_nome="Teste", numero_pessoas=2,
            garcom=garcom, status="aberta")
        self.client.force_login(garcom)
        resposta = self.client.get(reverse("conta_lancar", args=[conta.pk]))
        self.assertContains(resposta, "pedidos/imagens/pizza-calabresa.svg")
        self.assertContains(resposta, "pedidos/imagens/batata-com-cheddar-e-bacon.svg")
        self.client.force_login(self.admin)
        resposta = self.client.get(reverse("admin_crud_lista", args=["produtos"]))
        self.assertContains(resposta, "miniatura-produto")
        self.assertContains(resposta, "pedidos/imagens/coca-cola-2l.svg")

    def test_produto_novo_sem_imagem_usa_fallback(self):
        novo = Produto.objects.create(
            nome="Pizza Nova da Casa", tipo="pizza",
            preco=Decimal("50.00"), ativo=True)
        self.assertEqual(novo.imagem, "")
        self.assertEqual(novo.imagem_arquivo, "pedidos/imagens/pizza-calabresa.svg")
        resposta = self.client.get(reverse("cardapio"))
        self.assertContains(resposta, "Pizza Nova da Casa")
        self.assertContains(resposta, "pizza-calabresa.svg")
        # URL externa tem prioridade sobre a foto de exemplo.
        novo.imagem_url = "https://exemplo.com/foto.jpg"
        novo.save()
        resposta = self.client.get(reverse("produto_detalhe", args=[novo.pk]))
        self.assertContains(resposta, "https://exemplo.com/foto.jpg")

    def test_seed_nao_apaga_imagem_editada(self):
        from django.core.management import call_command
        calabresa = Produto.objects.get(nome="Calabresa")
        calabresa.imagem = "pizza-pepperoni.jpg"
        calabresa.save()
        call_command("seed", verbosity=0)
        calabresa.refresh_from_db()
        self.assertEqual(calabresa.imagem, "pizza-pepperoni.jpg")
        self.assertEqual(Produto.objects.count(), 20)


class PrimeiroClienteTest(TestCase):
    """Configuração da pizzaria, segurança demo, seed e backup."""

    def setUp(self):
        self.admin = User.objects.create_user(
            "dono", password="senha-forte-123", is_staff=True, is_superuser=True)
        self.cliente = User.objects.create_user(
            "maria", password="senha-forte-123", first_name="Maria")
        grupo_caixa = Group.objects.create(name="Caixa")
        self.caixa = User.objects.create_user("caixa-real", password="senha-forte-123")
        self.caixa.groups.add(grupo_caixa)
        self.pizza = Produto.objects.create(
            nome="Calabresa", tipo="pizza", preco=Decimal("45.00"),
            preco_p=Decimal("29.90"), preco_m=Decimal("45.00"),
            preco_g=Decimal("55.90"), ativo=True)

    def _configurar(self, **campos):
        config = ConfiguracaoPizzaria.atual()
        for campo, valor in campos.items():
            setattr(config, campo, valor)
        config.save()
        return config

    def test_configuracao_padrao_e_registro_unico(self):
        config = ConfiguracaoPizzaria.atual()
        self.assertEqual(config.nome, "Meu Pedido")
        self.assertEqual(config.taxa_entrega, Decimal("7.00"))
        outra = ConfiguracaoPizzaria(nome="Outra")
        outra.save()
        self.assertEqual(ConfiguracaoPizzaria.objects.count(), 1)
        self.assertEqual(ConfiguracaoPizzaria.atual().nome, "Outra")

    def test_so_admin_edita_configuracao(self):
        url = reverse("admin_configuracao")
        self.assertEqual(self.client.get(url).status_code, 302)  # deslogado
        self.client.force_login(self.cliente)
        self.assertEqual(self.client.get(url).status_code, 302)
        self.client.force_login(self.caixa)  # caixa vê painel, mas não configura
        self.assertEqual(self.client.get(url).status_code, 302)
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(url).status_code, 200)
        resposta = self.client.post(url, {
            "nome": "Pizzaria do Sol", "slogan": "A melhor da cidade",
            "whatsapp": "(86) 98888-7777", "telefone": "",
            "endereco": "Rua A, 100 — Centro, Pedro II",
            "taxa_entrega": "9.50", "pedido_minimo": "30.00",
            "horario_funcionamento": "Ter a dom, 18h às 23h",
            "cor_principal": "#1b5e20", "logo_url": "https://exemplo.com/logo.png",
        })
        self.assertRedirects(resposta, url)
        config = ConfiguracaoPizzaria.atual()
        self.assertEqual(config.nome, "Pizzaria do Sol")
        self.assertEqual(config.taxa_entrega, Decimal("9.50"))
        self.assertEqual(config.whatsapp_link, "https://wa.me/5586988887777")

    def test_configuracao_aparece_no_cliente_e_na_impressao(self):
        self._configurar(nome="Pizzaria do Sol", slogan="A melhor da cidade",
                         whatsapp="(86) 98888-7777",
                         endereco="Rua A, 100 — Centro",
                         horario_funcionamento="Ter a dom, 18h às 23h",
                         cor_principal="#1b5e20",
                         logo_url="https://exemplo.com/logo.png")
        for nome_url in ("home", "cardapio"):
            resposta = self.client.get(reverse(nome_url))
            self.assertContains(resposta, "Pizzaria do Sol")
            self.assertContains(resposta, "https://wa.me/5586988887777")
            self.assertContains(resposta, "#1b5e20")
            self.assertContains(resposta, "https://exemplo.com/logo.png")
        # Comanda e conta impressas com o nome/contatos da pizzaria.
        mesa = Mesa.objects.create(numero=1)
        conta = ContaMesa.objects.create(mesa=mesa, cliente_nome="Maria")
        pedido = Pedido.objects.create(
            cliente=None, origem="salao", modalidade="salao", conta=conta,
            forma_pagamento="mesa", total=Decimal("45.00"))
        self.client.force_login(self.admin)
        comanda = self.client.get(reverse("imprimir_comanda", args=[pedido.pk]))
        self.assertContains(comanda, "PIZZARIA DO SOL")
        conta_imp = self.client.get(reverse("imprimir_conta", args=[conta.pk]))
        self.assertContains(conta_imp, "PIZZARIA DO SOL")
        self.assertContains(conta_imp, "Rua A, 100")
        self.assertContains(conta_imp, "(86) 98888-7777")

    def test_taxa_de_entrega_e_pedido_minimo_da_configuracao(self):
        self._configurar(taxa_entrega=Decimal("9.50"),
                         pedido_minimo=Decimal("60.00"))
        self.client.force_login(self.cliente)
        self.client.post(reverse("carrinho_adicionar", args=[self.pizza.pk]),
                         {"quantidade": 1, "tamanho": "M"})
        carrinho_resp = self.client.get(reverse("carrinho"))
        self.assertContains(carrinho_resp, "9,50")   # taxa nova no carrinho
        self.assertContains(carrinho_resp, "60,00")  # pedido mínimo avisado
        # Abaixo do mínimo: checkout volta para o carrinho, sem criar pedido.
        resposta = self.client.get(reverse("checkout"))
        self.assertRedirects(resposta, reverse("carrinho"))
        self.assertEqual(Pedido.objects.count(), 0)
        # Atingindo o mínimo, o pedido sai com a taxa configurada.
        self.client.post(reverse("carrinho_adicionar", args=[self.pizza.pk]),
                         {"quantidade": 1, "tamanho": "M"})
        resposta = self.client.post(reverse("checkout"), {
            "modalidade": "entrega", "forma_pagamento": "pix",
            "endereco": "Rua B, 200 — Centro", "telefone": "(86) 98888-7777",
        })
        pedido = Pedido.objects.get()
        self.assertEqual(pedido.taxa_entrega, Decimal("9.50"))
        self.assertEqual(pedido.total, Decimal("99.50"))

    def test_aviso_senha_demo_no_painel_e_some_apos_trocar(self):
        User.objects.create_user("admin", password="admin123",
                                 is_staff=True, is_superuser=True)
        User.objects.create_user("garcom", password="garcom123")
        self.client.force_login(self.admin)
        resposta = self.client.get(reverse("admin_dashboard"))
        self.assertContains(resposta, "usuários de demonstração")
        self.assertContains(resposta, "admin, garcom")
        # Trocar a senha e desativar o outro some com o aviso.
        demo_admin = User.objects.get(username="admin")
        demo_admin.set_password("senha-nova-forte-789")
        demo_admin.save()
        User.objects.filter(username="garcom").update(is_active=False)
        resposta = self.client.get(reverse("admin_dashboard"))
        self.assertNotContains(resposta, "usuários de demonstração")

    def test_preparar_cliente_cria_admin_e_desativa_demo(self):
        import os
        from io import StringIO
        from unittest.mock import patch

        from django.core.management import call_command
        User.objects.create_user("admin", password="admin123",
                                 is_staff=True, is_superuser=True)
        User.objects.create_user("garcom", password="garcom123")
        with patch.dict(os.environ, {"SENHA_TESTE_ADMIN": "senha-do-cliente-456"}):
            call_command("preparar_cliente", admin_usuario="dona-maria",
                         admin_nome="Maria Dona", senha_env="SENHA_TESTE_ADMIN",
                         stdout=StringIO())
        dona = User.objects.get(username="dona-maria")
        self.assertTrue(dona.is_staff and dona.is_superuser and dona.is_active)
        self.assertTrue(dona.check_password("senha-do-cliente-456"))
        self.assertFalse(User.objects.get(username="admin").is_active)
        self.assertFalse(User.objects.get(username="garcom").is_active)

    def test_seed_sem_demo_nao_cria_usuarios_demo(self):
        from django.core.management import call_command
        from django.test import override_settings
        with override_settings(MEU_PEDIDO_DEMO=False):
            call_command("seed", verbosity=0)
        self.assertEqual(Produto.objects.count(), 20)
        self.assertTrue(ConfiguracaoPizzaria.objects.exists())
        self.assertEqual(Mesa.objects.count(), 12)
        for username in ("admin", "garcom", "cozinha", "caixa", "cliente"):
            self.assertFalse(User.objects.filter(username=username).exists(),
                             username)
        self.assertEqual(Pedido.objects.count(), 0)
        self.assertEqual(Cupom.objects.count(), 0)

    def test_seed_nao_reativa_demo_desativado_nem_reseta_senha(self):
        from django.core.management import call_command
        garcom = User.objects.create_user("garcom", password="senha-trocada-123")
        garcom.is_active = False
        garcom.save()
        call_command("seed", verbosity=0)
        garcom.refresh_from_db()
        self.assertFalse(garcom.is_active)
        self.assertTrue(garcom.check_password("senha-trocada-123"))

    def test_exportar_dados_json_e_csv_sem_senhas(self):
        import csv
        import json
        import tempfile
        from pathlib import Path

        from django.core.management import call_command
        self._configurar(nome="Pizzaria do Sol")
        Pedido.objects.create(cliente=self.cliente, total=Decimal("45.00"))
        with tempfile.TemporaryDirectory() as pasta:
            destino = Path(pasta) / "backup.json"
            call_command("exportar_dados", formato="json",
                         saida=str(destino), verbosity=0)
            dados = json.loads(destino.read_text(encoding="utf-8"))
            self.assertEqual(dados["configuracao_pizzaria"]["nome"],
                             "Pizzaria do Sol")
            self.assertEqual(len(dados["produtos"]), 1)
            self.assertEqual(len(dados["pedidos"]), 1)
            texto = destino.read_text(encoding="utf-8")
            self.assertNotIn("password", texto)
            self.assertNotIn("pbkdf2", texto)

            pasta_csv = Path(pasta) / "csv"
            call_command("exportar_dados", formato="csv",
                         saida=str(pasta_csv), verbosity=0)
            for arquivo in ("produtos.csv", "clientes.csv", "pedidos.csv",
                            "itens_pedido.csv", "contas_mesa.csv"):
                self.assertTrue((pasta_csv / arquivo).exists(), arquivo)
            with (pasta_csv / "produtos.csv").open(encoding="utf-8-sig") as f:
                linhas = list(csv.DictReader(f))
            self.assertEqual(linhas[0]["nome"], "Calabresa")

    def test_database_url_postgres_e_parseada(self):
        from meupedido.settings import database_from_url
        config = database_from_url(
            "postgresql://usuario:senha%40forte@host.exemplo:6543/meupedido"
            "?sslmode=require")
        self.assertEqual(config["ENGINE"], "django.db.backends.postgresql")
        self.assertEqual(config["NAME"], "meupedido")
        self.assertEqual(config["USER"], "usuario")
        self.assertEqual(config["PASSWORD"], "senha@forte")
        self.assertEqual(config["HOST"], "host.exemplo")
        self.assertEqual(config["PORT"], "6543")
        self.assertEqual(config["OPTIONS"], {"sslmode": "require"})
