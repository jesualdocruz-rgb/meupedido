"""Carrinho guardado na sessão. Preços sempre recalculados no servidor."""
import uuid
from decimal import Decimal

from .models import Adicional, Borda, ConfiguracaoPizzaria, Cupom, Produto, moeda


def _itens_sessao(request):
    return request.session.setdefault("carrinho", [])


def tamanho_valido(produto, tamanho):
    """Pizza/batata: P, M ou G (padrão M). Demais produtos: sem tamanho."""
    if not produto.tem_tamanhos:
        return ""
    return tamanho if tamanho in ("P", "M", "G") else "M"


def adicionar(request, produto, quantidade=1, tamanho="", borda_id=None, adicional_ids=None, observacao=""):
    eh_pizza = produto.tipo == Produto.Tipo.PIZZA
    item = {
        "chave": uuid.uuid4().hex[:12],
        "produto_id": produto.pk,
        "quantidade": max(1, int(quantidade)),
        "tamanho": tamanho_valido(produto, tamanho),
        # Borda e adicionais são só da pizza (batata não pede borda).
        "borda_id": int(borda_id) if (borda_id and eh_pizza) else None,
        "adicional_ids": [int(i) for i in (adicional_ids or [])] if eh_pizza else [],
        "observacao": (observacao or "")[:200],
    }
    itens = _itens_sessao(request)
    itens.append(item)
    request.session["carrinho"] = itens
    request.session.modified = True
    return item


def atualizar_quantidade(request, chave, quantidade):
    itens = _itens_sessao(request)
    for item in itens:
        if item["chave"] == chave:
            item["quantidade"] = max(1, min(99, int(quantidade)))
    request.session["carrinho"] = itens
    request.session.modified = True


def remover(request, chave):
    request.session["carrinho"] = [i for i in _itens_sessao(request) if i["chave"] != chave]
    request.session.modified = True


def limpar(request):
    request.session["carrinho"] = []
    request.session.pop("cupom", None)
    request.session.modified = True


def preco_unitario(produto, tamanho="", borda=None, adicionais=()):
    """Preço calculado no servidor a partir do banco (nunca do navegador)."""
    if produto.tem_tamanhos:
        total = produto.preco_por_tamanho(tamanho_valido(produto, tamanho))
    else:
        total = moeda(produto.preco_atual)
    if produto.tipo == Produto.Tipo.PIZZA:
        if borda:
            total += borda.preco
        for adicional in adicionais:
            total += adicional.preco
    return moeda(total)


def detalhar(request):
    """Retorna (linhas, subtotal, desconto, taxa_entrega, total, cupom)."""
    linhas = []
    subtotal = Decimal("0.00")
    for item in _itens_sessao(request):
        produto = Produto.objects.filter(pk=item["produto_id"], ativo=True).first()
        if not produto:
            continue
        borda = Borda.objects.filter(pk=item.get("borda_id"), ativo=True).first()
        adicionais = list(
            Adicional.objects.filter(pk__in=item.get("adicional_ids", []), ativo=True)
        )
        unitario = preco_unitario(produto, item.get("tamanho", ""), borda, adicionais)
        linha_total = moeda(unitario * item["quantidade"])
        subtotal += linha_total
        opcoes = []
        if item.get("tamanho"):
            opcoes.append(f"Tamanho {item['tamanho']}")
        if borda:
            opcoes.append(f"Borda: {borda.nome}")
        if adicionais:
            opcoes.append("Adicionais: " + ", ".join(a.nome for a in adicionais))
        if item.get("observacao"):
            opcoes.append(f"Obs.: {item['observacao']}")
        linhas.append(
            {
                "chave": item["chave"],
                "produto": produto,
                "quantidade": item["quantidade"],
                "tamanho": item.get("tamanho", ""),
                "borda": borda,
                "adicionais": adicionais,
                "observacao": item.get("observacao", ""),
                "opcoes": " • ".join(opcoes),
                "preco_unitario": unitario,
                "total": linha_total,
            }
        )
    cupom = None
    desconto = Decimal("0.00")
    codigo = request.session.get("cupom")
    if codigo:
        cupom = Cupom.objects.filter(codigo__iexact=codigo).first()
        if cupom and cupom.valido:
            desconto = moeda(subtotal * Decimal(cupom.percentual) / Decimal(100))
        else:
            cupom = None
    # Taxa configurada pelo admin em Painel → Configuração da pizzaria.
    taxa = moeda(ConfiguracaoPizzaria.atual().taxa_entrega)
    total = moeda(subtotal - desconto + taxa)
    return linhas, moeda(subtotal), desconto, taxa, total, cupom


def quantidade_total(request):
    return sum(i.get("quantidade", 0) for i in request.session.get("carrinho", []))
