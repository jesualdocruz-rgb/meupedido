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
    path("entrar/", auth_views.LoginView.as_view(template_name="registration/login.html"), name="login"),
    path("sair/", auth_views.LogoutView.as_view(), name="logout"),
    # Cozinha / atendimento
    path("cozinha/", views.cozinha, name="cozinha"),
    path("cozinha/avancar/<int:pk>/", views.cozinha_avancar, name="cozinha_avancar"),
    # Painel administrativo
    path("painel/", views.admin_dashboard, name="admin_dashboard"),
    path("painel/pedidos/", views.admin_pedidos, name="admin_pedidos"),
    path("painel/pedidos/<int:pk>/", views.admin_pedido_detalhe, name="admin_pedido_detalhe"),
    path("painel/clientes/", views.admin_clientes, name="admin_clientes"),
    path("painel/clientes/<int:pk>/", views.admin_cliente_detalhe, name="admin_cliente_detalhe"),
    path("painel/entregas/", views.admin_entregas, name="admin_entregas"),
    path("painel/relatorios/", views.admin_relatorios, name="admin_relatorios"),
    path("painel/<str:recurso>/", views.admin_crud_lista, name="admin_crud_lista"),
    path("painel/<str:recurso>/novo/", views.admin_crud_form, name="admin_crud_novo"),
    path("painel/<str:recurso>/<int:pk>/editar/", views.admin_crud_form, name="admin_crud_editar"),
    path("painel/<str:recurso>/<int:pk>/excluir/", views.admin_crud_excluir, name="admin_crud_excluir"),
]
