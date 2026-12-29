from . import carrinho
from .views import cargo_usuario, eh_cozinha, eh_painel, eh_salao


def carrinho_resumo(request):
    u = request.user
    cargo = cargo_usuario(u)
    return {
        "carrinho_qtd": carrinho.quantidade_total(request),
        "pode_cozinha": eh_cozinha(u),
        "pode_salao": eh_salao(u),
        "pode_painel": eh_painel(u),
        "cargo_usuario": cargo,
        "eh_funcionario": cargo != "cliente",
    }
