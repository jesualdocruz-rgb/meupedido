"""Views do cliente, do salão (garçom/mesas), do painel e da cozinha."""
import uuid
from datetime import timedelta
from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib.auth.models import Group, User
from django.contrib.auth.views import LoginView
from django.db.models import ProtectedError
from django.db.models import Avg, Count, Q, Sum
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from . import carrinho
from .forms import (AdicionalForm, BordaForm, CadastroForm,
                    ConfiguracaoPizzariaForm, CupomForm, FuncionarioForm,
                    PerfilForm, ProdutoForm)
from .models import (
    CARGO_POR_GRUPO, GRUPO_POR_CARGO, Adicional, Borda, Categoria,
    ConfiguracaoPizzaria, ContaMesa, Cupom, ItemPedido, Mesa, Pedido,
    PerfilCliente, PerfilFuncionario, Produto, moeda,
)
from .seguranca import usuarios_demo_com_senha_padrao

# ---------------------------------------------------------------- permissões

def grupos_usuario(usuario):
    if not usuario.is_authenticated:
        return set()
    return set(usuario.groups.values_list("name", flat=True))


def cargo_usuario(usuario):
    """Cargo do funcionário: administrador, garcom, cozinha, caixa ou cliente."""
    if not usuario.is_authenticated:
        return "cliente"
    if usuario.is_staff or usuario.is_superuser:
        return "administrador"
    perfil = getattr(usuario, "perfil_funcionario", None)
    if perfil is not None:
        return perfil.cargo
    for grupo in grupos_usuario(usuario):
        if grupo in CARGO_POR_GRUPO:
            return CARGO_POR_GRUPO[grupo]
    return "cliente"


def eh_admin(usuario):
    return usuario.is_authenticated and usuario.is_staff


def eh_painel(usuario):
    """Painel administrativo: administrador e caixa."""
    return usuario.is_authenticated and (
        usuario.is_staff or "Caixa" in grupos_usuario(usuario))


def eh_salao(usuario):
    """Salão/mesas: garçom, caixa e administrador."""
    return usuario.is_authenticated and (
        usuario.is_staff or grupos_usuario(usuario) & {"Garçom", "Caixa"})


def eh_cozinha(usuario):
    return usuario.is_authenticated and (
        usuario.is_staff or "Cozinha" in grupos_usuario(usuario))


admin_required = user_passes_test(eh_admin, login_url="login")
painel_required = user_passes_test(eh_painel, login_url="login")
salao_required = user_passes_test(eh_salao, login_url="login")
cozinha_required = user_passes_test(eh_cozinha, login_url="login")


class LoginMeuPedidoView(LoginView):
    """Login com redirecionamento conforme o cargo do funcionário."""

    template_name = "registration/login.html"

    def get_success_url(self):
        proxima = self.get_redirect_url()
        if proxima:
            return proxima
        from django.urls import reverse
        destino = {
            "administrador": "admin_dashboard",
            "caixa": "admin_dashboard",
            "garcom": "salao_mesas",
            "cozinha": "cozinha",
        }.get(cargo_usuario(self.request.user), "home")
        return reverse(destino)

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
    config = ConfiguracaoPizzaria.atual()
    return render(request, "pedidos/carrinho.html", {
        "linhas": linhas, "subtotal": subtotal, "desconto": desconto,
        "taxa_entrega": taxa, "total": total, "cupom": cupom,
        "pedido_minimo": config.pedido_minimo,
        "falta_minimo": moeda(max(config.pedido_minimo - (subtotal - desconto),
                                  Decimal("0.00"))),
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
            messages.success(
                request,
                f"Cadastro realizado! Bem-vindo(a) à {ConfiguracaoPizzaria.atual().nome}.")
            return redirect("home")
    else:
        form = CadastroForm()
    return render(request, "registration/cadastro.html", {"form": form})


@login_required
def perfil(request):
    perfil_obj, _ = PerfilCliente.objects.get_or_create(usuario=request.user)
    config = ConfiguracaoPizzaria.atual()
    if config.pedido_minimo and (subtotal - desconto) < config.pedido_minimo:
        falta = moeda(config.pedido_minimo - (subtotal - desconto))
        messages.warning(
            request,
            f"Pedido mínimo de R$ {config.pedido_minimo}: faltam R$ {falta} "
            "em produtos para finalizar. Adicione mais itens ao carrinho.")
        return redirect("carrinho")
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
    config = ConfiguracaoPizzaria.atual()
    if config.pedido_minimo and (subtotal - desconto) < config.pedido_minimo:
        falta = moeda(config.pedido_minimo - (subtotal - desconto))
        messages.warning(
            request,
            f"Pedido mínimo de R$ {config.pedido_minimo}: faltam R$ {falta} "
            "em produtos para finalizar. Adicione mais itens ao carrinho.")
        return redirect("carrinho")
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
            cliente=request.user, modalidade=modalidade, origem=modalidade,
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
    # Cliente só vê o próprio pedido; equipe (cozinha/salão/admin) vê qualquer um.
    if eh_cozinha(request.user) or eh_salao(request.user):
        pedido = get_object_or_404(Pedido.objects.prefetch_related("itens"), pk=pk)
    else:
        pedido = get_object_or_404(
            Pedido.objects.prefetch_related("itens"), pk=pk, cliente=request.user)
    fluxo = Pedido.FLUXO if pedido.modalidade == "entrega" else Pedido.FLUXO_SALAO
    rotulos = dict(Pedido.Status.choices)
    if pedido.eh_salao:
        rotulos["pronto"] = "Pronto para servir"
        rotulos["entregue"] = "Servido na mesa (Concluído)"
    etapas = [{"codigo": c, "rotulo": rotulos[c],
               "concluida": pedido.status != "cancelado"
               and fluxo.index(c) <= (fluxo.index(pedido.status) if pedido.status in fluxo else -1)}
              for c in fluxo]
    return render(request, "pedidos/pedido_detalhe.html", {"pedido": pedido, "etapas": etapas})


@login_required
def pedido_status_json(request, pk):
    if eh_cozinha(request.user) or eh_salao(request.user):
        pedido = get_object_or_404(Pedido, pk=pk)
    else:
        pedido = get_object_or_404(Pedido, pk=pk, cliente=request.user)
    return JsonResponse({
        "id": pedido.pk, "status": pedido.status,
        "status_rotulo": pedido.status_rotulo,
        "atualizado_em": pedido.atualizado_em.isoformat(),
    })

# ---------------------------------------------------------------- cozinha

@cozinha_required
def cozinha(request):
    ativos = (Pedido.objects.exclude(status__in=["entregue", "cancelado"])
              .select_related("cliente", "conta__mesa", "garcom")
              .prefetch_related("itens").order_by("criado_em"))
    prontos = ativos.filter(status="pronto")
    return render(request, "pedidos/cozinha.html", {"pedidos": ativos, "prontos": prontos})


@cozinha_required
@require_POST
def cozinha_avancar(request, pk):
    pedido = get_object_or_404(Pedido, pk=pk)
    pedido.avancar_status()
    messages.success(request, f"Pedido #{pedido.pk} agora está: {pedido.status_rotulo}.")
    return redirect("cozinha")

# ---------------------------------------------------------------- admin

def _faturamento(desde, ate=None):
    pedidos = (Pedido.objects.exclude(status="cancelado").exclude(origem="salao")
               .filter(criado_em__gte=desde))
    contas = ContaMesa.objects.filter(status="fechada", fechada_em__gte=desde)
    if ate:
        pedidos = pedidos.filter(criado_em__lt=ate)
        contas = contas.filter(fechada_em__lt=ate)
    valor_pedidos = pedidos.aggregate(v=Sum("total"))["v"] or Decimal("0.00")
    valor_salao = contas.aggregate(v=Sum("total"))["v"] or Decimal("0.00")
    qtd = pedidos.count() + contas.count()
    valor = moeda(valor_pedidos + valor_salao)
    return {"valor": valor, "qtd": qtd,
            "ticket": moeda(valor / qtd) if qtd else None,
            "valor_salao": moeda(valor_salao), "qtd_salao": contas.count(),
            "valor_delivery": moeda(valor_pedidos)}


@painel_required
def admin_dashboard(request):
    hoje = timezone.localdate()
    inicio_hoje = timezone.make_aware(timezone.datetime(hoje.year, hoje.month, hoje.day))
    ctx = {
        "hoje": _faturamento(inicio_hoje),
        "semana": _faturamento(inicio_hoje - timedelta(days=6)),
        "mes": _faturamento(inicio_hoje - timedelta(days=29)),
        "pendentes": Pedido.objects.exclude(status__in=["entregue", "cancelado"]).count(),
        "total_clientes": User.objects.filter(is_staff=False)
                           .exclude(groups__name__in=list(GRUPO_POR_CARGO.values()))
                           .distinct().count(),
        "ultimos_pedidos": Pedido.objects.select_related(
            "cliente", "conta__mesa", "garcom")[:8],
        "mesas_ocupadas": ContaMesa.objects.filter(
            status__in=["aberta", "aguardando_conta"]).count(),
        "mesas_total": Mesa.objects.filter(ativa=True).count(),
        "funcionarios_ativos": User.objects.filter(is_active=True).filter(
            Q(is_staff=True) | Q(groups__name__in=list(GRUPO_POR_CARGO.values()))
        ).distinct().count(),
    }
    ctx["vendas_salao_hoje"] = ctx["hoje"]["valor_salao"]
    # Aviso de segurança do primeiro cliente (só para o administrador).
    ctx["usuarios_demo_senha_padrao"] = (
        usuarios_demo_com_senha_padrao() if request.user.is_staff else [])
    return render(request, "pedidos/admin_dashboard.html", ctx)


@admin_required
def admin_configuracao(request):
    """Configuração da pizzaria do cliente (só administrador)."""
    config = ConfiguracaoPizzaria.atual()
    if request.method == "POST":
        form = ConfiguracaoPizzariaForm(request.POST, instance=config)
        if form.is_valid():
            form.save()
            messages.success(
                request,
                f"Configuração salva! O site agora é da {config.nome}: "
                "nome, cor, taxa de entrega e contatos já valem nas telas "
                "do cliente e na impressão.")
            return redirect("admin_configuracao")
    else:
        form = ConfiguracaoPizzariaForm(instance=config)
    return render(request, "pedidos/admin_configuracao.html", {
        "form": form, "config": config,
        "usuarios_demo_senha_padrao": usuarios_demo_com_senha_padrao(),
    })


@painel_required
def admin_pedidos(request):
    pedidos = (Pedido.objects.select_related("cliente", "conta__mesa", "garcom")
               .prefetch_related("itens"))
    status = request.GET.get("status", "")
    if status:
        pedidos = pedidos.filter(status=status)
    return render(request, "pedidos/admin_pedidos.html",
                  {"pedidos": pedidos[:100], "status": status, "status_opcoes": Pedido.Status.choices})


@painel_required
def admin_pedido_detalhe(request, pk):
    pedido = get_object_or_404(
        Pedido.objects.select_related("cliente", "conta__mesa", "garcom")
        .prefetch_related("itens"), pk=pk)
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
                .exclude(groups__name__in=list(GRUPO_POR_CARGO.values()))
                .annotate(qtd_pedidos=Count("pedidos", distinct=True),
                          gasto=Sum("pedidos__total"))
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


@painel_required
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

# ---------------------------------------------------------------- salão / mesas

def _decimal(valor, padrao=None):
    try:
        texto = str(valor).strip()
        if "," in texto:
            texto = texto.replace(".", "").replace(",", ".")
        return Decimal(texto)
    except (InvalidOperation, ValueError, AttributeError):
        return padrao


def _garcons_ativos():
    return (User.objects.filter(is_active=True, groups__name="Garçom")
            .order_by("first_name", "username").distinct())


def _mesas_com_contas():
    return (Mesa.objects.filter(ativa=True)
            .prefetch_related("contas__pedidos__itens", "contas__garcom"))


@salao_required
def salao_mesas(request):
    mesas = list(_mesas_com_contas())
    return render(request, "pedidos/salao_mesas.html", {
        "mesas": mesas,
        "ocupadas": sum(1 for m in mesas if m.conta_aberta),
        "aguardando": sum(1 for m in mesas if m.status_salao == "aguardando_conta"),
    })


@salao_required
def mesa_detalhe(request, pk):
    """Abre a conta da mesa ou mostra a conta já aberta."""
    mesa = get_object_or_404(Mesa, pk=pk, ativa=True)
    conta = mesa.conta_aberta
    if conta:
        return redirect("conta_detalhe", pk=conta.pk)
    if request.method == "POST":
        garcom = None
        garcom_id = request.POST.get("garcom") or ""
        if garcom_id:
            garcom = _garcons_ativos().filter(pk=garcom_id).first()
        if garcom is None and cargo_usuario(request.user) == "garcom":
            garcom = request.user
        try:
            pessoas = max(1, min(50, int(request.POST.get("numero_pessoas", 2))))
        except ValueError:
            pessoas = 2
        conta = ContaMesa.objects.create(
            mesa=mesa, cliente_nome=request.POST.get("cliente_nome", "").strip()[:120],
            numero_pessoas=pessoas, garcom=garcom)
        messages.success(request, f"Mesa {mesa.numero} aberta. Bom atendimento!")
        return redirect("conta_detalhe", pk=conta.pk)
    return render(request, "pedidos/mesa_abrir.html",
                  {"mesa": mesa, "garcons": _garcons_ativos()})


@salao_required
def conta_detalhe(request, pk):
    conta = get_object_or_404(
        ContaMesa.objects.select_related("mesa", "garcom")
        .prefetch_related("pedidos__itens"), pk=pk)
    subtotal, taxa, desconto, total = conta.calcular()
    if conta.status == ContaMesa.Status.FECHADA:
        total = conta.total
    return render(request, "pedidos/conta_detalhe.html", {
        "conta": conta, "subtotal": subtotal, "taxa": taxa,
        "desconto": desconto, "total": total,
        "imprimir_pedido": request.GET.get("imprimir", ""),
    })


@salao_required
@require_POST
def conta_solicitar(request, pk):
    conta = get_object_or_404(ContaMesa, pk=pk)
    if conta.status == ContaMesa.Status.ABERTA:
        conta.status = ContaMesa.Status.AGUARDANDO_CONTA
        conta.save(update_fields=["status"])
        messages.info(request, f"Mesa {conta.mesa.numero} aguardando a conta.")
    return redirect("conta_detalhe", pk=pk)


@salao_required
@require_POST
def conta_reabrir(request, pk):
    conta = get_object_or_404(ContaMesa, pk=pk)
    if conta.status == ContaMesa.Status.AGUARDANDO_CONTA:
        conta.status = ContaMesa.Status.ABERTA
        conta.save(update_fields=["status"])
        messages.info(request, f"Mesa {conta.mesa.numero} voltou para atendimento.")
    return redirect("conta_detalhe", pk=pk)


# Montagem do pedido do salão guardada na sessão, por conta.
def _chave_montagem(conta):
    return f"salao_itens_{conta.pk}"


def _montagem_detalhar(request, conta):
    linhas, subtotal = [], Decimal("0.00")
    for item in request.session.get(_chave_montagem(conta), []):
        produto = Produto.objects.filter(pk=item["produto_id"], ativo=True).first()
        if not produto:
            continue
        borda = Borda.objects.filter(pk=item.get("borda_id"), ativo=True).first()
        adicionais = list(Adicional.objects.filter(
            pk__in=item.get("adicional_ids", []), ativo=True))
        unitario = carrinho.preco_unitario(produto, item.get("tamanho", ""), borda, adicionais)
        total_linha = moeda(unitario * item["quantidade"])
        subtotal += total_linha
        opcoes = []
        if item.get("tamanho"):
            opcoes.append(f"Tamanho {item['tamanho']}")
        if borda:
            opcoes.append(f"Borda: {borda.nome}")
        if adicionais:
            opcoes.append("Adicionais: " + ", ".join(a.nome for a in adicionais))
        if item.get("observacao"):
            opcoes.append(f"Obs.: {item['observacao']}")
        linhas.append({"chave": item["chave"], "produto": produto,
                       "quantidade": item["quantidade"], "tamanho": item.get("tamanho", ""),
                       "borda": borda, "adicionais": adicionais,
                       "observacao": item.get("observacao", ""),
                       "opcoes": " • ".join(opcoes),
                       "preco_unitario": unitario, "total": total_linha})
    return linhas, moeda(subtotal)


@salao_required
def conta_lancar(request, pk):
    """Garçom monta e envia o pedido da mesa para a cozinha."""
    conta = get_object_or_404(ContaMesa.objects.select_related("mesa", "garcom"), pk=pk)
    if not conta.esta_aberta:
        messages.error(request, "Esta conta já foi fechada.")
        return redirect("conta_detalhe", pk=pk)
    if request.method == "POST":
        acao = request.POST.get("acao", "adicionar")
        chave = _chave_montagem(conta)
        itens = request.session.get(chave, [])
        if acao == "adicionar":
            produto = get_object_or_404(Produto, pk=request.POST.get("produto"), ativo=True)
            try:
                quantidade = max(1, min(99, int(request.POST.get("quantidade", 1))))
            except ValueError:
                quantidade = 1
            eh_pizza = produto.tipo == Produto.Tipo.PIZZA
            itens.append({
                "chave": uuid.uuid4().hex[:12], "produto_id": produto.pk,
                "quantidade": quantidade,
                "tamanho": carrinho.tamanho_valido(
                    produto, request.POST.get("tamanho", "M")),
                "borda_id": int(request.POST["borda"])
                            if (eh_pizza and request.POST.get("borda")) else None,
                "adicional_ids": [int(i) for i in request.POST.getlist("adicionais")]
                                 if eh_pizza else [],
                "observacao": request.POST.get("observacao", "")[:200],
            })
            request.session[chave] = itens
            request.session.modified = True
            messages.success(request, f"{produto.nome} entrou no pedido da Mesa {conta.mesa.numero}.")
            return redirect("conta_lancar", pk=pk)
        if acao == "remover":
            request.session[chave] = [i for i in itens if i["chave"] != request.POST.get("chave")]
            request.session.modified = True
            return redirect("conta_lancar", pk=pk)
        if acao == "enviar":
            linhas, subtotal = _montagem_detalhar(request, conta)
            if not linhas:
                messages.error(request, "Adicione pelo menos um item antes de enviar.")
                return redirect("conta_lancar", pk=pk)
            garcom = conta.garcom
            if garcom is None and cargo_usuario(request.user) == "garcom":
                garcom = request.user
            pedido = Pedido.objects.create(
                cliente=None, origem=Pedido.Origem.SALAO, modalidade=Pedido.Modalidade.SALAO,
                conta=conta, garcom=garcom, forma_pagamento=Pedido.Pagamento.MESA,
                subtotal=subtotal, desconto=Decimal("0.00"),
                taxa_entrega=Decimal("0.00"), total=subtotal,
                observacao=request.POST.get("observacao_pedido", "")[:500])
            for linha in linhas:
                ItemPedido.objects.create(
                    pedido=pedido, produto=linha["produto"], nome=linha["produto"].nome,
                    tipo=linha["produto"].tipo, tamanho=linha["tamanho"],
                    borda=linha["borda"].nome if linha["borda"] else "",
                    adicionais=", ".join(a.nome for a in linha["adicionais"]),
                    observacao=linha["observacao"],
                    preco_unitario=linha["preco_unitario"], quantidade=linha["quantidade"])
            request.session.pop(chave, None)
            request.session.modified = True
            if conta.status == ContaMesa.Status.AGUARDANDO_CONTA:
                conta.status = ContaMesa.Status.ABERTA
                conta.save(update_fields=["status"])
            messages.success(
                request,
                f"Pedido #{pedido.pk} da Mesa {conta.mesa.numero} enviado para a cozinha!")
            return redirect(f"{conta_detalhe_url(conta)}?imprimir={pedido.pk}")
    linhas, subtotal = _montagem_detalhar(request, conta)
    produtos = Produto.objects.filter(ativo=True).select_related("categoria")
    return render(request, "pedidos/conta_lancar.html", {
        "conta": conta, "linhas": linhas, "subtotal": subtotal,
        "pizzas": [p for p in produtos if p.tipo == "pizza"],
        "batatas": [p for p in produtos if p.tipo == "batata"],
        "bebidas": [p for p in produtos if p.tipo == "bebida"],
        "acompanhamentos": [p for p in produtos if p.tipo == "acompanhamento"],
        "bordas": Borda.objects.filter(ativo=True),
        "adicionais": Adicional.objects.filter(ativo=True),
        "tamanhos": Produto.TAMANHOS,
    })


def conta_detalhe_url(conta):
    from django.urls import reverse
    return reverse("conta_detalhe", args=[conta.pk])


@salao_required
def conta_fechar(request, pk):
    conta = get_object_or_404(
        ContaMesa.objects.select_related("mesa", "garcom")
        .prefetch_related("pedidos__itens"), pk=pk)
    if not conta.esta_aberta:
        messages.info(request, "Esta conta já foi fechada.")
        return redirect("conta_detalhe", pk=pk)
    if request.method == "POST":
        incluir_taxa = request.POST.get("incluir_taxa") == "on"
        desconto = _decimal(request.POST.get("desconto", "0"), Decimal("0.00"))
        pagamento = request.POST.get("forma_pagamento", "")
        subtotal, taxa, desconto_aplicado, total = conta.calcular(incluir_taxa, desconto)
        if pagamento not in dict(ContaMesa.Pagamento.choices):
            messages.error(request, "Escolha a forma de pagamento para fechar a mesa.")
        else:
            recebido, troco = total, Decimal("0.00")
            if pagamento == "dinheiro":
                recebido = _decimal(request.POST.get("valor_recebido", ""), None)
                if recebido is None or recebido < total:
                    messages.error(
                        request,
                        f"Valor recebido insuficiente: a conta é R$ {total}. "
                        "Informe quanto o cliente pagou em dinheiro.")
                    return render(request, "pedidos/conta_fechar.html", _fechar_ctx(conta))
                troco = moeda(recebido - total)
            conta.incluir_taxa_servico = incluir_taxa
            conta.desconto = desconto_aplicado
            conta.forma_pagamento = pagamento
            conta.valor_recebido = moeda(recebido)
            conta.troco = troco
            conta.total = total
            conta.status = ContaMesa.Status.FECHADA
            conta.fechada_em = timezone.now()
            conta.save()
            messages.success(
                request,
                f"Mesa {conta.mesa.numero} fechada: R$ {total} "
                f"({conta.get_forma_pagamento_display()}). Mesa liberada!")
            return redirect("conta_detalhe", pk=pk)
    return render(request, "pedidos/conta_fechar.html", _fechar_ctx(conta))


def _fechar_ctx(conta):
    subtotal, taxa, desconto, total = conta.calcular()
    return {"conta": conta, "subtotal": subtotal, "taxa": taxa,
            "desconto": desconto, "total": total}


@salao_required
@require_POST
def conta_cancelar(request, pk):
    conta = get_object_or_404(ContaMesa, pk=pk)
    if conta.esta_aberta and conta.subtotal == 0:
        conta.status = ContaMesa.Status.CANCELADA
        conta.fechada_em = timezone.now()
        conta.save(update_fields=["status", "fechada_em"])
        messages.info(request, f"Conta da Mesa {conta.mesa.numero} cancelada (sem consumo).")
        return redirect("salao_mesas")
    messages.error(request, "Só dá para cancelar conta aberta e sem consumo.")
    return redirect("conta_detalhe", pk=pk)


# ---------------------------------------------------------------- impressão

def _pode_imprimir_comanda(usuario):
    return eh_cozinha(usuario) or eh_salao(usuario)


@user_passes_test(_pode_imprimir_comanda, login_url="login")
def imprimir_comanda(request, pk):
    pedido = get_object_or_404(
        Pedido.objects.select_related("cliente", "conta__mesa", "garcom")
        .prefetch_related("itens"), pk=pk)
    return render(request, "pedidos/imprimir_comanda.html", {"pedido": pedido})


@salao_required
def imprimir_conta(request, pk):
    conta = get_object_or_404(
        ContaMesa.objects.select_related("mesa", "garcom")
        .prefetch_related("pedidos__itens"), pk=pk)
    if conta.status == ContaMesa.Status.FECHADA:
        subtotal, taxa, desconto, total = conta.calcular()
        total = conta.total
    else:
        # Prévia da conta com as opções escolhidas na tela de fechamento.
        incluir = request.GET.get("incluir_taxa")
        incluir_taxa = conta.incluir_taxa_servico if incluir is None else incluir == "1"
        desconto = _decimal(request.GET.get("desconto", ""), conta.desconto)
        subtotal, taxa, desconto, total = conta.calcular(incluir_taxa, desconto)
    itens = [item for pedido in conta.pedidos.all()
             if pedido.status != Pedido.Status.CANCELADO
             for item in pedido.itens.all()]
    return render(request, "pedidos/imprimir_conta.html", {
        "conta": conta, "itens": itens, "subtotal": subtotal, "taxa": taxa,
        "desconto": desconto, "total": total,
        "incluir_taxa": taxa > 0 or conta.incluir_taxa_servico,
    })


# ---------------------------------------------------------------- painel: mesas e funcionários

@painel_required
def admin_mesas(request):
    contas_abertas = (ContaMesa.objects.filter(status__in=["aberta", "aguardando_conta"])
                      .select_related("mesa", "garcom").prefetch_related("pedidos__itens")
                      .order_by("mesa__numero"))
    contas_fechadas = (ContaMesa.objects.filter(status="fechada")
                       .select_related("mesa", "garcom")[:30])
    return render(request, "pedidos/admin_mesas.html", {
        "mesas": list(_mesas_com_contas()),
        "contas_abertas": contas_abertas, "contas_fechadas": contas_fechadas,
    })


def _funcionarios_qs():
    return (User.objects.filter(
                Q(is_staff=True) | Q(groups__name__in=list(GRUPO_POR_CARGO.values()))
                | Q(perfil_funcionario__isnull=False))
            .select_related("perfil_funcionario").prefetch_related("groups")
            .distinct().order_by("first_name", "username"))


@admin_required
def admin_funcionarios(request):
    funcionarios = []
    for usuario in _funcionarios_qs():
        perfil = getattr(usuario, "perfil_funcionario", None)
        funcionarios.append({
            "usuario": usuario, "cargo": cargo_usuario(usuario),
            "cargo_rotulo": dict(
                [("administrador", "Administrador"), ("garcom", "Garçom"),
                 ("cozinha", "Cozinha"), ("caixa", "Caixa")]
            ).get(cargo_usuario(usuario), "—"),
            "telefone": perfil.telefone if perfil else "",
        })
    return render(request, "pedidos/admin_funcionarios.html",
                  {"funcionarios": funcionarios})


@admin_required
def admin_funcionario_form(request, pk=None):
    funcionario = get_object_or_404(User, pk=pk) if pk else None
    if request.method == "POST":
        form = FuncionarioForm(request.POST, funcionario=funcionario)
        if form.is_valid():
            dados = form.cleaned_data
            if funcionario is not None and funcionario.pk == request.user.pk:
                dados["cargo"] = cargo_usuario(funcionario)
                dados["ativo"] = True
            if funcionario is None:
                funcionario = User(username=dados["username"])
            funcionario.first_name = dados["nome"]
            funcionario.username = dados["username"]
            funcionario.email = dados["email"]
            funcionario.is_active = dados["ativo"]
            if dados["senha"]:
                funcionario.set_password(dados["senha"])
            funcionario.is_staff = dados["cargo"] == "administrador" or funcionario.is_superuser
            funcionario.save()
            grupo, _ = Group.objects.get_or_create(name=GRUPO_POR_CARGO[dados["cargo"]])
            funcionario.groups.set([grupo])
            PerfilFuncionario.objects.update_or_create(
                usuario=funcionario,
                defaults={"cargo": dados["cargo"], "telefone": dados["telefone"]})
            messages.success(
                request,
                f"Funcionário {dados['nome']} salvo. Login: {dados['username']} "
                f"({dict(form.fields['cargo'].choices)[dados['cargo']]}).")
            return redirect("admin_funcionarios")
    else:
        inicial = {}
        if funcionario is not None:
            perfil = getattr(funcionario, "perfil_funcionario", None)
            inicial = {
                "nome": funcionario.first_name, "username": funcionario.username,
                "email": funcionario.email, "cargo": cargo_usuario(funcionario),
                "telefone": perfil.telefone if perfil else "",
                "ativo": funcionario.is_active,
            }
        form = FuncionarioForm(initial=inicial, funcionario=funcionario)
    return render(request, "pedidos/admin_funcionario_form.html",
                  {"form": form, "funcionario": funcionario})


@admin_required
@require_POST
def admin_funcionario_alternar(request, pk):
    funcionario = get_object_or_404(User, pk=pk)
    if funcionario.pk == request.user.pk:
        messages.error(request, "Você não pode desativar o seu próprio acesso.")
        return redirect("admin_funcionarios")
    funcionario.is_active = not funcionario.is_active
    funcionario.save(update_fields=["is_active"])
    estado = "ativado" if funcionario.is_active else "desativado (não entra mais)"
    messages.success(request, f"Funcionário {funcionario.username} {estado}.")
    return redirect("admin_funcionarios")


@admin_required
def admin_funcionario_excluir(request, pk):
    funcionario = get_object_or_404(User, pk=pk)
    if funcionario.pk == request.user.pk:
        messages.error(request, "Você não pode excluir o seu próprio acesso.")
        return redirect("admin_funcionarios")
    if request.method == "POST":
        nome = funcionario.username
        try:
            funcionario.delete()
        except ProtectedError:
            messages.error(
                request,
                "Este funcionário tem pedidos ligados a ele e não pode ser excluído. "
                "Desative o acesso em vez de excluir.")
            return redirect("admin_funcionarios")
        messages.success(request, f"Funcionário {nome} excluído.")
        return redirect("admin_funcionarios")
    return render(request, "pedidos/admin_funcionario_excluir.html",
                  {"funcionario": funcionario})
