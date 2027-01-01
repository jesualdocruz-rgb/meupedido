from django.contrib.auth import views as auth_views
from django.urls import path

from . import views

urlpatterns = [
    # Cliente
    path("", views.home, name="home"),
    path("cardapio/", views.cardapio, name="cardapio"),
    path("produto/<int:pk>/", views.produto_detalhe, name="produto_detalhe"),
    path("carrinho/", views.carrinho_view, name="carrinho"),
    path("carrinho/adicionar/<int:pk>/", views.carrinho_adicionar, name="carrinho_adicionar"),
    path("carrinho/atualizar/<str:chave>/", views.carrinho_atualizar, name="carrinho_atualizar"),
    path("carrinho/remover/<str:chave>/", views.carrinho_remover, name="carrinho_remover"),
    path("carrinho/cupom/", views.cupom_aplicar, name="cupom_aplicar"),
    path("carrinho/cupom/remover/", views.cupom_remover, name="cupom_remover"),
    path("finalizar/", views.checkout, name="checkout"),
    path("meus-pedidos/", views.meus_pedidos, name="meus_pedidos"),
    path("pedido/<int:pk>/", views.pedido_detalhe, name="pedido_detalhe"),
    path("pedido/<int:pk>/status.json", views.pedido_status_json, name="pedido_status_json"),
    path("perfil/", views.perfil, name="perfil"),
    # Autenticação
    path("cadastro/", views.cadastro, name="cadastro"),
    path("entrar/", views.LoginMeuPedidoView.as_view(), name="login"),
    path("sair/", auth_views.LogoutView.as_view(), name="logout"),
    # Cozinha / atendimento
    path("cozinha/", views.cozinha, name="cozinha"),
    path("cozinha/avancar/<int:pk>/", views.cozinha_avancar, name="cozinha_avancar"),
    path("cozinha/comanda/<int:pk>/imprimir/", views.imprimir_comanda, name="imprimir_comanda"),
    # Salão: garçom e mesas
    path("salao/", views.salao_mesas, name="salao_mesas"),
    path("salao/mesa/<int:pk>/", views.mesa_detalhe, name="mesa_detalhe"),
    path("salao/conta/<int:pk>/", views.conta_detalhe, name="conta_detalhe"),
    path("salao/conta/<int:pk>/lancar/", views.conta_lancar, name="conta_lancar"),
    path("salao/conta/<int:pk>/solicitar-conta/", views.conta_solicitar, name="conta_solicitar"),
    path("salao/conta/<int:pk>/reabrir/", views.conta_reabrir, name="conta_reabrir"),
    path("salao/conta/<int:pk>/fechar/", views.conta_fechar, name="conta_fechar"),
    path("salao/conta/<int:pk>/cancelar/", views.conta_cancelar, name="conta_cancelar"),
    path("salao/conta/<int:pk>/imprimir/", views.imprimir_conta, name="imprimir_conta"),
    # Painel administrativo
    path("painel/", views.admin_dashboard, name="admin_dashboard"),
    path("painel/pedidos/", views.admin_pedidos, name="admin_pedidos"),
    path("painel/pedidos/<int:pk>/", views.admin_pedido_detalhe, name="admin_pedido_detalhe"),
    path("painel/clientes/", views.admin_clientes, name="admin_clientes"),
    path("painel/clientes/<int:pk>/", views.admin_cliente_detalhe, name="admin_cliente_detalhe"),
    path("painel/entregas/", views.admin_entregas, name="admin_entregas"),
    path("painel/relatorios/", views.admin_relatorios, name="admin_relatorios"),
    path("painel/mesas/", views.admin_mesas, name="admin_mesas"),
    path("painel/configuracao/", views.admin_configuracao, name="admin_configuracao"),
    path("painel/funcionarios/", views.admin_funcionarios, name="admin_funcionarios"),
    path("painel/funcionarios/novo/", views.admin_funcionario_form, name="admin_funcionario_novo"),
    path("painel/funcionarios/<int:pk>/editar/", views.admin_funcionario_form, name="admin_funcionario_editar"),
    path("painel/funcionarios/<int:pk>/alternar/", views.admin_funcionario_alternar, name="admin_funcionario_alternar"),
    path("painel/funcionarios/<int:pk>/excluir/", views.admin_funcionario_excluir, name="admin_funcionario_excluir"),
    path("painel/<str:recurso>/", views.admin_crud_lista, name="admin_crud_lista"),
    path("painel/<str:recurso>/novo/", views.admin_crud_form, name="admin_crud_novo"),
    path("painel/<str:recurso>/<int:pk>/editar/", views.admin_crud_form, name="admin_crud_editar"),
    path("painel/<str:recurso>/<int:pk>/excluir/", views.admin_crud_excluir, name="admin_crud_excluir"),
]
