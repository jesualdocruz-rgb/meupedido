from . import carrinho


def carrinho_resumo(request):
    u = request.user
    pode_cozinha = u.is_authenticated and (u.is_staff or u.groups.filter(name="Cozinha").exists())
    return {"carrinho_qtd": carrinho.quantidade_total(request), "pode_cozinha": pode_cozinha}
