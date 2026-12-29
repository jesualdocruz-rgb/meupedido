"""Views do cliente, do painel administrativo e da cozinha."""
from datetime import timedelta
from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib.auth.models import User
from django.db.models import Avg, Count, Q, Sum
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from . import carrinho
from .forms import AdicionalForm, BordaForm, CadastroForm, CupomForm, PerfilForm, ProdutoForm
from .models import (
    Adicional, Borda, Categoria, Cupom, ItemPedido, Pedido, PerfilCliente, Produto, moeda,
)

# ---------------------------------------------------------------- permissões

def eh_admin(usuario):
    return usuario.is_authenticated and usuario.is_staff


def eh_cozinha(usuario):
    return usuario.is_authenticated and (
        usuario.is_staff or usuario.groups.filter(name="Cozinha").exists()
    )


admin_required = user_passes_test(eh_admin, login_url="login")
cozinha_required = user_passes_test(eh_cozinha, login_url="login")

# ---------------------------------------------------------------- cliente

def home(request):
    destaques = Produto.objects.filter(ativo=True, destaque=True)[:8]
    promocoes = [p for p in Produto.objects.filter(ativo=True) if p.em_promocao][:8]
    return render(request, "pedidos/home.html", {"destaques": destaques, "promocoes": promocoes})


def cardapio(request):
    produtos = Produto.objects.filter(ativo=True).select_related("categoria")
    tipo = request.GET.get("tipo", "")
    busca = request.GET.get("q", "").strip()
    if tipo in dict(Produto.Tipo.choices):
        produtos = produtos.filter(tipo=tipo)
    if busca:
        produtos = produtos.filter(Q(nome__icontains=busca) | Q(descricao__icontains=busca))
    return render(request, "pedidos/cardapio.html", {
        "produtos": produtos, "tipo": tipo, "busca": busca,
        "tipos": Produto.Tipo.choices, "categorias": Categoria.objects.all(),
    })


def produto_detalhe(request, pk):
    produto = get_object_or_404(Produto, pk=pk, ativo=True)
    bordas = Borda.objects.filter(ativo=True)
    adicionais = Adicional.objects.filter(ativo=True)
    precos_tamanho = {t: str(produto.preco_por_tamanho(t)) for t, _ in Produto.TAMANHOS}
    return render(request, "pedidos/produto.html", {
        "produto": produto, "bordas": bordas, "adicionais": adicionais,
        "tamanhos": Produto.TAMANHOS, "precos_tamanho": precos_tamanho,
    })


@require_POST
def carrinho_adicionar(request, pk):
    produto = get_object_or_404(Produto, pk=pk, ativo=True)
    try:
        quantidade = int(request.POST.get("quantidade", 1))
    except ValueError:
        quantidade = 1
    carrinho.adicionar(
        request, produto, quantidade=quantidade,
        tamanho=request.POST.get("tamanho", "M"),
        borda_id=request.POST.get("borda") or None,
        adicional_ids=request.POST.getlist("adicionais"),
        observacao=request.POST.get("observacao", ""),
    )
    messages.success(request, f"{produto.nome} adicionado ao carrinho.")
    return redirect("carrinho")


def carrinho_view(request):
    linhas, subtotal, desconto, taxa, total, cupom = carrinho.detalhar(request)
    return render(request, "pedidos/carrinho.html", {
        "linhas": linhas, "subtotal": subtotal, "desconto": desconto,
        "taxa_entrega": taxa, "total": total, "cupom": cupom,
    })


@require_POST
def carrinho_atualizar(request, chave):
    try:
        quantidade = int(request.POST.get("quantidade", 1))
    except ValueError:
        quantidade = 1
    carrinho.atualizar_quantidade(request, chave, quantidade)
    return redirect("carrinho")


@require_POST
def carrinho_remover(request, chave):
    carrinho.remover(request, chave)
    messages.info(request, "Item removido do carrinho.")
    return redirect("carrinho")


@require_POST
def cupom_aplicar(request):
    codigo = request.POST.get("codigo", "").strip().upper()
    cupom = Cupom.objects.filter(codigo__iexact=codigo).first()
    if cupom and cupom.valido:
        request.session["cupom"] = cupom.codigo
        messages.success(request, f"Cupom {cupom.codigo} aplicado: {cupom.percentual}% de desconto!")
    else:
        messages.error(request, "Cupom inválido ou expirado.")
    return redirect("carrinho")


@require_POST
def cupom_remover(request):
    request.session.pop("cupom", None)
    messages.info(request, "Cupom removido.")
    return redirect("carrinho")


def cadastro(request):
    if request.method == "POST":
        form = CadastroForm(request.POST)
        if form.is_valid():
            usuario = form.save()
            login(request, usuario)
            messages.success(request, "Cadastro realizado! Bem-vindo(a) à Meu Pedido.")
            return redirect("home")
    else:
        form = CadastroForm()
    return render(request, "registration/cadastro.html", {"form": form})


@login_required
def perfil(request):
    perfil_obj, _ = PerfilCliente.objects.get_or_create(usuario=request.user)
    if request.method == "POST":
        form = PerfilForm(request.POST, instance=perfil_obj)
        if form.is_valid():
            form.save()
            messages.success(request, "Perfil e endereço atualizados.")
            return redirect("perfil")
    else:
        form = PerfilForm(instance=perfil_obj)
    return render(request, "pedidos/perfil.html", {"form": form, "perfil": perfil_obj})


@login_required
def checkout(request):
    linhas, subtotal, desconto, taxa, total, cupom = carrinho.detalhar(request)
    if not linhas:
        messages.warning(request, "Seu carrinho está vazio.")
        return redirect("cardapio")
    perfil_obj, _ = PerfilCliente.objects.get_or_create(usuario=request.user)
    if request.method == "POST":
        modalidade = request.POST.get("modalidade", "entrega")
        pagamento = request.POST.get("forma_pagamento", "pix")
        endereco = request.POST.get("endereco", "").strip()
        telefone = request.POST.get("telefone", "").strip()
        if modalidade == "entrega" and not endereco:
            messages.error(request, "Informe o endereço de entrega.")
            return render(request, "pedidos/checkout.html", _checkout_ctx(
                linhas, subtotal, desconto, taxa, total, cupom, perfil_obj))
        troco = None
        if pagamento == "dinheiro" and request.POST.get("troco_para"):
            try:
                troco = Decimal(request.POST["troco_para"].replace(",", "."))
            except InvalidOperation:
                troco = None
        taxa_final = taxa if modalidade == "entrega" else Decimal("0.00")
        pedido = Pedido.objects.create(
            cliente=request.user, modalidade=modalidade,
            endereco_entrega=endereco if modalidade == "entrega" else "",
            telefone=telefone or perfil_obj.telefone,
            forma_pagamento=pagamento, troco_para=troco,
            cupom_codigo=cupom.codigo if cupom else "",
            subtotal=subtotal, desconto=desconto, taxa_entrega=taxa_final,
            total=moeda(subtotal - desconto + taxa_final),
            observacao=request.POST.get("observacao", "")[:500],
        )
        for linha in linhas:
            ItemPedido.objects.create(
                pedido=pedido, produto=linha["produto"], nome=linha["produto"].nome,
                tipo=linha["produto"].tipo, tamanho=linha["tamanho"],
                borda=linha["borda"].nome if linha["borda"] else "",
                adicionais=", ".join(a.nome for a in linha["adicionais"]),
                observacao=linha["observacao"],
                preco_unitario=linha["preco_unitario"], quantidade=linha["quantidade"],
            )
        carrinho.limpar(request)
        messages.success(request, f"Pedido #{pedido.pk} recebido! Acompanhe o status abaixo.")
        return redirect("pedido_detalhe", pk=pedido.pk)
    return render(request, "pedidos/checkout.html", _checkout_ctx(
        linhas, subtotal, desconto, taxa, total, cupom, perfil_obj))


def _checkout_ctx(linhas, subtotal, desconto, taxa, total, cupom, perfil_obj):
    return {"linhas": linhas, "subtotal": subtotal, "desconto": desconto,
            "taxa_entrega": taxa, "total": total, "cupom": cupom, "perfil": perfil_obj}


@login_required
def meus_pedidos(request):
    pedidos = request.user.pedidos.prefetch_related("itens")
    return render(request, "pedidos/meus_pedidos.html", {"pedidos": pedidos})


@login_required
def pedido_detalhe(request, pk):
    # Cliente só vê o próprio pedido; admin/cozinha podem ver qualquer um.
    if eh_cozinha(request.user):
        pedido = get_object_or_404(Pedido.objects.prefetch_related("itens"), pk=pk)
    else:
        pedido = get_object_or_404(
            Pedido.objects.prefetch_related("itens"), pk=pk, cliente=request.user)
    fluxo = Pedido.FLUXO if pedido.modalidade == "entrega" else [
        "recebido", "em_preparacao", "pronto", "entregue"]
    rotulos = dict(Pedido.Status.choices)
    etapas = [{"codigo": c, "rotulo": rotulos[c],
               "concluida": pedido.status != "cancelado"
               and fluxo.index(c) <= (fluxo.index(pedido.status) if pedido.status in fluxo else -1)}
              for c in fluxo]
    return render(request, "pedidos/pedido_detalhe.html", {"pedido": pedido, "etapas": etapas})


@login_required
def pedido_status_json(request, pk):
    if eh_cozinha(request.user):
        pedido = get_object_or_404(Pedido, pk=pk)
    else:
        pedido = get_object_or_404(Pedido, pk=pk, cliente=request.user)
    return JsonResponse({
        "id": pedido.pk, "status": pedido.status,
        "status_rotulo": pedido.get_status_display(),
        "atualizado_em": pedido.atualizado_em.isoformat(),
    })

# ---------------------------------------------------------------- cozinha

@cozinha_required
def cozinha(request):
    ativos = (Pedido.objects.exclude(status__in=["entregue", "cancelado"])
              .prefetch_related("itens").order_by("criado_em"))
    prontos = ativos.filter(status="pronto")
    return render(request, "pedidos/cozinha.html", {"pedidos": ativos, "prontos": prontos})


@cozinha_required
@require_POST
def cozinha_avancar(request, pk):
    pedido = get_object_or_404(Pedido, pk=pk)
    novo = pedido.avancar_status()
    messages.success(request, f"Pedido #{pedido.pk} agora está: {dict(Pedido.Status.choices)[novo]}.")
    return redirect("cozinha")

# ---------------------------------------------------------------- admin

def _faturamento(desde, ate=None):
    qs = Pedido.objects.exclude(status="cancelado").filter(criado_em__gte=desde)
    if ate:
        qs = qs.filter(criado_em__lt=ate)
    return qs.aggregate(valor=Sum("total"), qtd=Count("id"), ticket=Avg("total"))


@admin_required
def admin_dashboard(request):
    hoje = timezone.localdate()
    inicio_hoje = timezone.make_aware(timezone.datetime(hoje.year, hoje.month, hoje.day))
    ctx = {
        "hoje": _faturamento(inicio_hoje),
        "semana": _faturamento(inicio_hoje - timedelta(days=6)),
        "mes": _faturamento(inicio_hoje - timedelta(days=29)),
        "pendentes": Pedido.objects.exclude(status__in=["entregue", "cancelado"]).count(),
        "total_clientes": User.objects.filter(is_staff=False).count(),
        "ultimos_pedidos": Pedido.objects.select_related("cliente")[:8],
    }
    return render(request, "pedidos/admin_dashboard.html", ctx)


@admin_required
def admin_pedidos(request):
    pedidos = Pedido.objects.select_related("cliente").prefetch_related("itens")
    status = request.GET.get("status", "")
    if status:
        pedidos = pedidos.filter(status=status)
    return render(request, "pedidos/admin_pedidos.html",
                  {"pedidos": pedidos[:100], "status": status, "status_opcoes": Pedido.Status.choices})


@admin_required
def admin_pedido_detalhe(request, pk):
    pedido = get_object_or_404(Pedido.objects.select_related("cliente").prefetch_related("itens"), pk=pk)
    if request.method == "POST":
        novo = request.POST.get("status")
        if novo in dict(Pedido.Status.choices):
            pedido.status = novo
            pedido.entregador = request.POST.get("entregador", pedido.entregador)
            pedido.save()
            messages.success(request, f"Pedido #{pedido.pk} atualizado.")
            return redirect("admin_pedido_detalhe", pk=pk)
    return render(request, "pedidos/admin_pedido_detalhe.html",
                  {"pedido": pedido, "status_opcoes": Pedido.Status.choices})


@admin_required
def admin_clientes(request):
    clientes = (User.objects.filter(is_staff=False)
                .annotate(qtd_pedidos=Count("pedidos"), gasto=Sum("pedidos__total"))
                .order_by("-date_joined"))
    return render(request, "pedidos/admin_clientes.html", {"clientes": clientes})


@admin_required
def admin_cliente_detalhe(request, pk):
    cliente = get_object_or_404(User, pk=pk)
    perfil_obj = PerfilCliente.objects.filter(usuario=cliente).first()
    return render(request, "pedidos/admin_cliente_detalhe.html",
                  {"cliente": cliente, "perfil": perfil_obj, "pedidos": cliente.pedidos.all()[:30]})


@admin_required
def admin_entregas(request):
    entregas = (Pedido.objects.filter(modalidade="entrega",
                                      status__in=["pronto", "saiu_para_entrega"])
                .select_related("cliente").prefetch_related("itens").order_by("criado_em"))
    return render(request, "pedidos/admin_entregas.html", {"entregas": entregas})


@admin_required
def admin_relatorios(request):
    hoje = timezone.localdate()
    dias = []
    for i in range(13, -1, -1):
        dia = hoje - timedelta(days=i)
        inicio = timezone.make_aware(timezone.datetime(dia.year, dia.month, dia.day))
        dados = _faturamento(inicio, inicio + timedelta(days=1))
        dias.append({"dia": dia, "total": dados["valor"] or Decimal("0"), "qtd": dados["qtd"]})
    maior = max((d["total"] for d in dias), default=Decimal("0")) or Decimal("1")
    for d in dias:
        d["percentual"] = int(d["total"] * 100 / maior)
    inicio_hoje = timezone.make_aware(timezone.datetime(hoje.year, hoje.month, hoje.day))
    ctx = {"dias": dias, "hoje": _faturamento(inicio_hoje),
           "semana": _faturamento(inicio_hoje - timedelta(days=6)),
           "mes": _faturamento(inicio_hoje - timedelta(days=29))}
    return render(request, "pedidos/admin_relatorios.html", ctx)


# CRUD genérico do painel (produtos, bordas, adicionais, cupons)
CRUD = {
    "produtos": (Produto, ProdutoForm, "Produtos"),
    "bordas": (Borda, BordaForm, "Bordas recheadas"),
    "adicionais": (Adicional, AdicionalForm, "Ingredientes adicionais"),
    "cupons": (Cupom, CupomForm, "Cupons de desconto"),
}


@admin_required
def admin_crud_lista(request, recurso):
    if recurso not in CRUD:
        raise Http404
    modelo, _form, titulo = CRUD[recurso]
    return render(request, "pedidos/admin_crud_lista.html",
                  {"objetos": modelo.objects.all(), "recurso": recurso, "titulo": titulo})


@admin_required
def admin_crud_form(request, recurso, pk=None):
    if recurso not in CRUD:
        raise Http404
    modelo, form_cls, titulo = CRUD[recurso]
    objeto = get_object_or_404(modelo, pk=pk) if pk else None
    if request.method == "POST":
        form = form_cls(request.POST, instance=objeto)
        if form.is_valid():
            form.save()
            messages.success(request, f"{titulo[:-1] if titulo.endswith('s') else titulo} salvo com sucesso.")
            return redirect("admin_crud_lista", recurso=recurso)
    else:
        form = form_cls(instance=objeto)
    return render(request, "pedidos/admin_crud_form.html",
                  {"form": form, "recurso": recurso, "titulo": titulo, "objeto": objeto})


@admin_required
def admin_crud_excluir(request, recurso, pk):
    if recurso not in CRUD:
        raise Http404
    modelo, _form, titulo = CRUD[recurso]
    objeto = get_object_or_404(modelo, pk=pk)
    if request.method == "POST":
        objeto.delete()
        messages.success(request, "Registro excluído.")
        return redirect("admin_crud_lista", recurso=recurso)
    return render(request, "pedidos/admin_crud_excluir.html",
                  {"objeto": objeto, "recurso": recurso, "titulo": titulo})
