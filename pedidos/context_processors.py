from . import carrinho
from .models import ConfiguracaoPizzaria
from .views import cargo_usuario, eh_cozinha, eh_painel, eh_salao


def carrinho_resumo(request):
    u = request.user
    cargo = cargo_usuario(u)
    return {
        # Nome/logo/cor/contatos da pizzaria do cliente, em todas as telas.
        "pizzaria": ConfiguracaoPizzaria.atual(),
        "carrinho_qtd": carrinho.quantidade_total(request),
        "pode_cozinha": eh_cozinha(u),
        "pode_salao": eh_salao(u),
        "pode_painel": eh_painel(u),
        "cargo_usuario": cargo,
        "eh_funcionario": cargo != "cliente",
    }
