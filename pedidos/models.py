"""Modelos do sistema Meu Pedido (pizzaria)."""
from decimal import Decimal, ROUND_HALF_UP

from django.conf import settings
from django.db import models
from django.utils import timezone

CENT = Decimal("0.01")


def moeda(valor):
    return Decimal(valor).quantize(CENT, rounding=ROUND_HALF_UP)


class Categoria(models.Model):
    nome = models.CharField(max_length=80, unique=True)
    ordem = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["ordem", "nome"]
        verbose_name = "Categoria"
        verbose_name_plural = "Categorias"

    def __str__(self):
        return self.nome


class Produto(models.Model):
    class Tipo(models.TextChoices):
        PIZZA = "pizza", "Pizza"
        BEBIDA = "bebida", "Bebida"
        ACOMPANHAMENTO = "acompanhamento", "Acompanhamento"

    # Multiplicadores de preço por tamanho (preço base = tamanho M).
    MULTIPLICADORES = {"P": Decimal("0.75"), "M": Decimal("1.00"), "G": Decimal("1.40")}
    TAMANHOS = [("P", "Pequena (P)"), ("M", "Média (M)"), ("G", "Grande (G)")]

    categoria = models.ForeignKey(
        Categoria, on_delete=models.PROTECT, related_name="produtos", null=True, blank=True
    )
    nome = models.CharField(max_length=120)
    tipo = models.CharField(max_length=20, choices=Tipo.choices, default=Tipo.PIZZA)
    descricao = models.TextField(blank=True)
    preco = models.DecimalField("Preço (tamanho M, se pizza)", max_digits=8, decimal_places=2)
    preco_promocional = models.DecimalField(
        "Preço promocional (opcional)", max_digits=8, decimal_places=2, null=True, blank=True
    )
    ativo = models.BooleanField(default=True)
    destaque = models.BooleanField("Destaque/promoção na página inicial", default=False)
    imagem_url = models.URLField("URL da imagem (opcional)", blank=True)
    emoji = models.CharField(max_length=8, default="🍕", help_text="Ícone exibido quando não há imagem.")

    class Meta:
        ordering = ["tipo", "nome"]
        verbose_name = "Produto"
        verbose_name_plural = "Produtos"

    def __str__(self):
        return self.nome

    @property
    def preco_atual(self):
        if self.preco_promocional and self.preco_promocional < self.preco:
            return self.preco_promocional
        return self.preco

    @property
    def em_promocao(self):
        return bool(self.preco_promocional and self.preco_promocional < self.preco)

    def preco_por_tamanho(self, tamanho="M"):
        mult = self.MULTIPLICADORES.get(tamanho, Decimal("1.00"))
        return moeda(self.preco_atual * mult)


class Borda(models.Model):
    nome = models.CharField(max_length=80, unique=True)
    preco = models.DecimalField(max_digits=8, decimal_places=2, default=0)
    ativo = models.BooleanField(default=True)

    class Meta:
        ordering = ["preco", "nome"]
        verbose_name = "Borda recheada"
        verbose_name_plural = "Bordas recheadas"

    def __str__(self):
        return f"{self.nome} (+R$ {self.preco})"


class Adicional(models.Model):
    nome = models.CharField(max_length=80, unique=True)
    preco = models.DecimalField(max_digits=8, decimal_places=2)
    ativo = models.BooleanField(default=True)

    class Meta:
        ordering = ["nome"]
        verbose_name = "Ingrediente adicional"
        verbose_name_plural = "Ingredientes adicionais"

    def __str__(self):
        return f"{self.nome} (+R$ {self.preco})"


class Cupom(models.Model):
    codigo = models.CharField(max_length=30, unique=True)
    percentual = models.PositiveIntegerField("Desconto (%)", help_text="Ex.: 10 = 10% de desconto.")
    ativo = models.BooleanField(default=True)
    valido_ate = models.DateField(null=True, blank=True)

    class Meta:
        ordering = ["codigo"]
        verbose_name = "Cupom de desconto"
        verbose_name_plural = "Cupons de desconto"

    def __str__(self):
        return f"{self.codigo} ({self.percentual}%)"

    @property
    def valido(self):
        if not self.ativo:
            return False
        if self.valido_ate and self.valido_ate < timezone.localdate():
            return False
        return True


class PerfilCliente(models.Model):
    usuario = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="perfil"
    )
    telefone = models.CharField(max_length=20, blank=True)
    rua = models.CharField(max_length=160, blank=True)
    numero = models.CharField(max_length=20, blank=True)
    bairro = models.CharField(max_length=80, blank=True)
    cidade = models.CharField(max_length=80, blank=True)
    cep = models.CharField(max_length=12, blank=True)
    complemento = models.CharField(max_length=120, blank=True)
    referencia = models.CharField(max_length=160, blank=True)

    class Meta:
        verbose_name = "Perfil do cliente"
        verbose_name_plural = "Perfis dos clientes"

    def __str__(self):
        return f"Perfil de {self.usuario.username}"

    @property
    def endereco_completo(self):
        partes = [
            f"{self.rua}, {self.numero}" if self.rua else "",
            self.bairro,
            self.cidade,
            f"CEP {self.cep}" if self.cep else "",
            self.complemento,
        ]
        return " — ".join(p for p in partes if p)


class Pedido(models.Model):
    class Status(models.TextChoices):
        RECEBIDO = "recebido", "Pedido recebido (Novo)"
        EM_PREPARACAO = "em_preparacao", "Em preparação (Cozinha)"
        PRONTO = "pronto", "Pronto"
        SAIU_PARA_ENTREGA = "saiu_para_entrega", "Saiu para entrega"
        ENTREGUE = "entregue", "Entregue (Concluído)"
        CANCELADO = "cancelado", "Cancelado"

    class Modalidade(models.TextChoices):
        ENTREGA = "entrega", "Entrega"
        RETIRADA = "retirada", "Retirada no estabelecimento"

    class Pagamento(models.TextChoices):
        PIX = "pix", "Pix"
        CARTAO = "cartao", "Cartão (na entrega/retirada)"
        DINHEIRO = "dinheiro", "Dinheiro"

    # Ordem do fluxo (sem o cancelado).
    FLUXO = ["recebido", "em_preparacao", "pronto", "saiu_para_entrega", "entregue"]

    cliente = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="pedidos"
    )
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.RECEBIDO)
    modalidade = models.CharField(max_length=10, choices=Modalidade.choices, default=Modalidade.ENTREGA)
    endereco_entrega = models.TextField(blank=True)
    telefone = models.CharField(max_length=20, blank=True)
    forma_pagamento = models.CharField(max_length=10, choices=Pagamento.choices, default=Pagamento.PIX)
    troco_para = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    cupom_codigo = models.CharField(max_length=30, blank=True)
    subtotal = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    desconto = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    taxa_entrega = models.DecimalField(max_digits=8, decimal_places=2, default=0)
    total = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    observacao = models.TextField(blank=True)
    entregador = models.CharField(max_length=80, blank=True)
    criado_em = models.DateTimeField(default=timezone.now, db_index=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-criado_em"]
        verbose_name = "Pedido"
        verbose_name_plural = "Pedidos"

    def __str__(self):
        return f"Pedido #{self.pk} — {self.get_status_display()}"

    @property
    def proximo_status(self):
        """Próximo status do fluxo, respeitando retirada (pronto -> entregue)."""
        if self.status in ("entregue", "cancelado"):
            return None
        if self.status == "pronto" and self.modalidade == "retirada":
            return "entregue"
        idx = self.FLUXO.index(self.status)
        return self.FLUXO[idx + 1] if idx + 1 < len(self.FLUXO) else None

    def avancar_status(self):
        proximo = self.proximo_status
        if proximo:
            self.status = proximo
            self.save(update_fields=["status", "atualizado_em"])
        return self.status


class ItemPedido(models.Model):
    pedido = models.ForeignKey(Pedido, on_delete=models.CASCADE, related_name="itens")
    produto = models.ForeignKey(Produto, on_delete=models.SET_NULL, null=True, blank=True)
    # Snapshot: guarda nome/preço/opções do momento da compra.
    nome = models.CharField(max_length=160)
    tipo = models.CharField(max_length=20, blank=True)
    tamanho = models.CharField(max_length=2, blank=True)
    borda = models.CharField(max_length=80, blank=True)
    adicionais = models.CharField(max_length=300, blank=True)
    observacao = models.CharField(max_length=200, blank=True)
    preco_unitario = models.DecimalField(max_digits=8, decimal_places=2)
    quantidade = models.PositiveIntegerField(default=1)

    class Meta:
        verbose_name = "Item do pedido"
        verbose_name_plural = "Itens do pedido"

    def __str__(self):
        return f"{self.quantidade}x {self.nome}"

    @property
    def subtotal(self):
        return moeda(self.preco_unitario * self.quantidade)

    @property
    def descricao_opcoes(self):
        partes = []
        if self.tamanho:
            partes.append(f"Tamanho {self.tamanho}")
        if self.borda:
            partes.append(f"Borda: {self.borda}")
        if self.adicionais:
            partes.append(f"Adicionais: {self.adicionais}")
        if self.observacao:
            partes.append(f"Obs.: {self.observacao}")
        return " • ".join(partes)
