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
        BATATA = "batata", "Batata"
        BEBIDA = "bebida", "Bebida"
        ACOMPANHAMENTO = "acompanhamento", "Acompanhamento"

    # Pizzas e batatas são vendidas nos tamanhos P, M e G, cada um com
    # preço próprio editável no painel (preco_p / preco_m / preco_g).
    # Os multiplicadores só servem para derivar preços na migração/seed
    # de produtos antigos (preço atual = tamanho M).
    MULTIPLICADORES = {"P": Decimal("0.75"), "M": Decimal("1.00"), "G": Decimal("1.40")}
    TAMANHOS = [("P", "Pequena (P)"), ("M", "Média (M)"), ("G", "Grande (G)")]
    TIPOS_COM_TAMANHO = (Tipo.PIZZA, Tipo.BATATA)

    categoria = models.ForeignKey(
        Categoria, on_delete=models.PROTECT, related_name="produtos", null=True, blank=True
    )
    nome = models.CharField(max_length=120)
    tipo = models.CharField(max_length=20, choices=Tipo.choices, default=Tipo.PIZZA)
    descricao = models.TextField(blank=True)
    preco = models.DecimalField(
        "Preço (único, ou tamanho M se pizza/batata)", max_digits=8, decimal_places=2)
    preco_p = models.DecimalField(
        "Preço P (pizza/batata)", max_digits=8, decimal_places=2, null=True, blank=True)
    preco_m = models.DecimalField(
        "Preço M (pizza/batata)", max_digits=8, decimal_places=2, null=True, blank=True)
    preco_g = models.DecimalField(
        "Preço G (pizza/batata)", max_digits=8, decimal_places=2, null=True, blank=True)
    preco_promocional = models.DecimalField(
        "Preço promocional (opcional)", max_digits=8, decimal_places=2, null=True, blank=True
    )
    ativo = models.BooleanField(default=True)
    destaque = models.BooleanField("Destaque/promoção na página inicial", default=False)
    # Foto de exemplo em pedidos/static/pedidos/imagens/ (só o nome do
    # arquivo, ex.: "pizza-calabresa.svg"). Vazio = foto genérica do tipo.
    # As fotos de exemplo são .svg texto com a foto embutida em base64,
    # para subirem ao GitHub (o conector só aceita arquivos UTF-8).
    imagem = models.CharField(
        "Imagem de exemplo (arquivo em static/pedidos/imagens)", max_length=120,
        blank=True,
        help_text="Nome do arquivo da foto, ex.: pizza-calabresa.svg "
                  "(também aceita .jpg da mesma pasta). Deixe vazio para usar a foto genérica da categoria.")
    imagem_url = models.URLField(
        "URL da imagem (opcional)", blank=True,
        help_text="Se preencher, esta URL tem prioridade sobre a imagem de exemplo.")
    emoji = models.CharField(max_length=8, default="🍕", help_text="Ícone exibido quando não há imagem.")

    # Foto genérica de cada tipo, para produto novo sem foto própria
    # nunca aparecer com imagem quebrada.
    IMAGEM_GENERICA = {
        Tipo.PIZZA: "pizza-calabresa.svg",
        Tipo.BATATA: "batata-frita.svg",
        Tipo.BEBIDA: "coca-cola-lata-350ml.svg",
        Tipo.ACOMPANHAMENTO: "pao-de-alho.svg",
    }

    class Meta:
        ordering = ["tipo", "nome"]
        verbose_name = "Produto"
        verbose_name_plural = "Produtos"

    def __str__(self):
        return self.nome

    @property
    def imagem_arquivo(self):
        """Caminho estático da foto do produto (própria ou genérica).

        Use nos templates com {% static produto.imagem_arquivo %}.
        A URL externa (imagem_url), quando preenchida, tem prioridade
        e é tratada no template.
        """
        arquivo = (self.imagem or "").strip() or self.IMAGEM_GENERICA.get(
            self.tipo, "pizza-calabresa.svg")
        return f"pedidos/imagens/{arquivo}"

    @property
    def imagem_alt(self):
        return f"Foto de {self.nome}"

    @property
    def tem_tamanhos(self):
        """Pizza e batata têm tamanhos P/M/G; os demais, preço único."""
        return self.tipo in self.TIPOS_COM_TAMANHO

    @property
    def eh_pizza(self):
        return self.tipo == self.Tipo.PIZZA

    @property
    def preco_atual(self):
        """Preço de referência (tamanho M, se tiver tamanhos)."""
        base = self.preco_m if (self.tem_tamanhos and self.preco_m) else self.preco
        if self.preco_promocional and self.preco_promocional < base:
            return self.preco_promocional
        return base

    @property
    def em_promocao(self):
        base = self.preco_m if (self.tem_tamanhos and self.preco_m) else self.preco
        return bool(self.preco_promocional and self.preco_promocional < base)

    def preco_por_tamanho(self, tamanho="M"):
        """Preço próprio de cada tamanho, editável no painel.

        Se algum preço de tamanho ainda não foi preenchido (produto
        antigo), deriva do preço atual pelos multiplicadores padrão.
        O preço promocional, quando existe, vale para o tamanho M.
        """
        tamanho = tamanho if tamanho in self.MULTIPLICADORES else "M"
        campo = {"P": self.preco_p, "M": self.preco_m, "G": self.preco_g}[tamanho]
        if campo:
            if tamanho == "M" and self.preco_promocional \
                    and self.preco_promocional < campo:
                return moeda(self.preco_promocional)
            return moeda(campo)
        return moeda(self.preco_atual * self.MULTIPLICADORES[tamanho])

    @property
    def precos_tamanhos(self):
        """[("P", "Pequena (P)", Decimal), ...] para exibir no cardápio."""
        return [(codigo, rotulo, self.preco_por_tamanho(codigo))
                for codigo, rotulo in self.TAMANHOS]

    @property
    def precos_tamanhos_texto(self):
        return " • ".join(f"{c} R$ {str(p).replace(chr(46), chr(44))}"
                          for c, _r, p in self.precos_tamanhos)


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


CARGOS_FUNCIONARIO = [
    ("administrador", "Administrador"),
    ("garcom", "Garçom"),
    ("cozinha", "Cozinha"),
    ("caixa", "Caixa"),
]
# Nome do grupo do Django correspondente a cada cargo.
GRUPO_POR_CARGO = {
    "administrador": "Administrador",
    "garcom": "Garçom",
    "cozinha": "Cozinha",
    "caixa": "Caixa",
}
CARGO_POR_GRUPO = {grupo: cargo for cargo, grupo in GRUPO_POR_CARGO.items()}


class PerfilFuncionario(models.Model):
    """Dados de funcionário ligados ao User (o cargo também vira grupo)."""

    usuario = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name="perfil_funcionario")
    cargo = models.CharField(max_length=20, choices=CARGOS_FUNCIONARIO, default="garcom")
    telefone = models.CharField(max_length=20, blank=True)

    class Meta:
        verbose_name = "Perfil de funcionário"
        verbose_name_plural = "Perfis de funcionários"

    def __str__(self):
        return f"{self.usuario.username} ({self.get_cargo_display()})"


class Mesa(models.Model):
    numero = models.PositiveIntegerField(unique=True)
    capacidade = models.PositiveIntegerField("Capacidade (pessoas)", default=4)
    ativa = models.BooleanField(default=True)

    class Meta:
        ordering = ["numero"]
        verbose_name = "Mesa do salão"
        verbose_name_plural = "Mesas do salão"

    def __str__(self):
        return f"Mesa {self.numero}"

    @property
    def conta_aberta(self):
        """Conta aberta/aguardando conta desta mesa, se houver."""
        for conta in self.contas.all():
            if conta.status in (ContaMesa.Status.ABERTA, ContaMesa.Status.AGUARDANDO_CONTA):
                return conta
        return None

    @property
    def status_salao(self):
        conta = self.conta_aberta
        if conta is None:
            return "livre"
        return "aguardando_conta" if conta.status == ContaMesa.Status.AGUARDANDO_CONTA else "ocupada"

    @property
    def status_salao_rotulo(self):
        return {"livre": "Livre", "ocupada": "Ocupada",
                "aguardando_conta": "Aguardando conta"}[self.status_salao]


class ContaMesa(models.Model):
    """Conta de uma mesa do salão, da abertura ao fechamento/pagamento."""

    class Status(models.TextChoices):
        ABERTA = "aberta", "Aberta"
        AGUARDANDO_CONTA = "aguardando_conta", "Aguardando conta"
        FECHADA = "fechada", "Fechada (paga)"
        CANCELADA = "cancelada", "Cancelada"

    class Pagamento(models.TextChoices):
        PIX = "pix", "Pix"
        CARTAO = "cartao", "Cartão"
        DINHEIRO = "dinheiro", "Dinheiro"
        MESA = "mesa", "Na conta da mesa"

    mesa = models.ForeignKey(Mesa, on_delete=models.PROTECT, related_name="contas")
    cliente_nome = models.CharField("Nome do cliente (opcional)", max_length=120, blank=True)
    numero_pessoas = models.PositiveIntegerField("Número de pessoas", default=2)
    garcom = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="contas_atendidas", verbose_name="Garçom responsável")
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.ABERTA)
    aberta_em = models.DateTimeField(default=timezone.now, db_index=True)
    fechada_em = models.DateTimeField(null=True, blank=True, db_index=True)
    incluir_taxa_servico = models.BooleanField("Incluir taxa de serviço", default=True)
    taxa_servico_percentual = models.DecimalField(
        "Taxa de serviço (%)", max_digits=5, decimal_places=2, default=Decimal("10.00"))
    desconto = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    forma_pagamento = models.CharField(
        max_length=10, choices=Pagamento.choices, blank=True)
    valor_recebido = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    troco = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    total = models.DecimalField("Total fechado", max_digits=10, decimal_places=2, default=0)
    observacao = models.TextField(blank=True)

    class Meta:
        ordering = ["-aberta_em"]
        verbose_name = "Conta de mesa"
        verbose_name_plural = "Contas de mesa"
        constraints = [
            # Uma mesa só pode ter uma conta aberta por vez.
            models.UniqueConstraint(
                fields=["mesa"],
                condition=models.Q(status__in=["aberta", "aguardando_conta"]),
                name="uma_conta_aberta_por_mesa"),
        ]

    def __str__(self):
        return f"Conta #{self.pk} — Mesa {self.mesa.numero} ({self.get_status_display()})"

    @property
    def esta_aberta(self):
        return self.status in (self.Status.ABERTA, self.Status.AGUARDANDO_CONTA)

    @property
    def subtotal(self):
        """Soma dos pedidos da mesa (sem os cancelados)."""
        total = Decimal("0.00")
        for pedido in self.pedidos.all():
            if pedido.status != Pedido.Status.CANCELADO:
                total += pedido.total
        return moeda(total)

    def calcular(self, incluir_taxa=None, desconto=None):
        """Retorna (subtotal, valor_taxa, desconto_aplicado, total)."""
        subtotal = self.subtotal
        if incluir_taxa is None:
            incluir_taxa = self.incluir_taxa_servico
        if desconto is None:
            desconto = self.desconto
        desconto = min(max(Decimal(desconto), Decimal("0.00")), subtotal)
        taxa = moeda(subtotal * self.taxa_servico_percentual / Decimal(100)) \
            if incluir_taxa else Decimal("0.00")
        total = moeda(max(subtotal + taxa - desconto, Decimal("0.00")))
        return subtotal, taxa, moeda(desconto), total

    @property
    def valor_taxa_servico(self):
        return self.calcular()[1]

    @property
    def total_atual(self):
        """Total da conta: o fechado, ou o calculado enquanto está aberta."""
        if self.status == self.Status.FECHADA:
            return self.total
        return self.calcular()[3]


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
        SALAO = "salao", "Salão (mesa)"

    class Origem(models.TextChoices):
        ENTREGA = "entrega", "Entrega"
        RETIRADA = "retirada", "Retirada"
        SALAO = "salao", "Salão"

    class Pagamento(models.TextChoices):
        PIX = "pix", "Pix"
        CARTAO = "cartao", "Cartão (na entrega/retirada)"
        DINHEIRO = "dinheiro", "Dinheiro"
        MESA = "mesa", "Na conta da mesa"

    # Ordem do fluxo (sem o cancelado). No salão/retirada não há
    # "saiu_para_entrega": pronto -> entregue (servido na mesa).
    FLUXO = ["recebido", "em_preparacao", "pronto", "saiu_para_entrega", "entregue"]
    FLUXO_SALAO = ["recebido", "em_preparacao", "pronto", "entregue"]

    cliente = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="pedidos",
        null=True, blank=True,
        help_text="Cliente do delivery/retirada. Pedido do salão fica sem cliente "
                  "e é ligado à conta da mesa.")
    origem = models.CharField(
        max_length=10, choices=Origem.choices, default=Origem.ENTREGA, db_index=True)
    conta = models.ForeignKey(
        ContaMesa, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="pedidos", verbose_name="Conta da mesa (salão)")
    garcom = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="pedidos_salao", verbose_name="Garçom (salão)")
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
    def eh_salao(self):
        return self.origem == self.Origem.SALAO or self.modalidade == self.Modalidade.SALAO

    @property
    def rotulo_origem(self):
        if self.eh_salao:
            if self.conta_id:
                return f"Salão · Mesa {self.conta.mesa.numero}"
            return "Salão"
        return "Entrega" if self.origem == self.Origem.ENTREGA else "Retirada"

    @property
    def status_rotulo(self):
        if self.eh_salao and self.status == "entregue":
            return "Servido na mesa (Concluído)"
        if self.eh_salao and self.status == "pronto":
            return "Pronto para servir"
        return self.get_status_display()

    @property
    def nome_cliente(self):
        if self.eh_salao:
            if self.conta_id and self.conta.cliente_nome:
                return self.conta.cliente_nome
            return self.rotulo_origem
        if self.cliente_id:
            return self.cliente.first_name or self.cliente.username
        return "Cliente"

    @property
    def proximo_status(self):
        """Próximo status do fluxo, respeitando retirada/salão (pronto -> entregue)."""
        if self.status in ("entregue", "cancelado"):
            return None
        fluxo = self.FLUXO_SALAO if (self.eh_salao or self.modalidade == "retirada") else self.FLUXO
        if self.status not in fluxo:
            return None
        idx = fluxo.index(self.status)
        return fluxo[idx + 1] if idx + 1 < len(fluxo) else None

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


class ConfiguracaoPizzaria(models.Model):
    """Dados da pizzaria do cliente (registro único, editável no painel).

    É o que transforma a demonstração "Meu Pedido" na loja do cliente:
    nome, slogan, WhatsApp, endereço, taxa de entrega, pedido mínimo,
    horário, cor principal e logo (por URL, sem upload de arquivo).
    Aparece no cabeçalho/home/rodapé do cliente e na impressão.
    """

    nome = models.CharField("Nome da pizzaria", max_length=120, default="Meu Pedido")
    slogan = models.CharField(
        max_length=200, blank=True,
        default="Pizzas artesanais, borda recheada e entrega rápida.")
    whatsapp = models.CharField(
        "WhatsApp (com DDD)", max_length=20, blank=True,
        help_text="Ex.: (86) 99999-0000. Vira botão/link de WhatsApp nas telas.")
    telefone = models.CharField(max_length=20, blank=True)
    endereco = models.CharField(max_length=250, blank=True)
    taxa_entrega = models.DecimalField(
        "Taxa de entrega (R$)", max_digits=8, decimal_places=2,
        default=Decimal("7.00"))
    pedido_minimo = models.DecimalField(
        "Pedido mínimo (R$, 0 = sem mínimo)", max_digits=8, decimal_places=2,
        default=Decimal("0.00"))
    horario_funcionamento = models.CharField(
        "Horário de funcionamento", max_length=160, blank=True,
        default="Aberto todos os dias, das 18h às 23h")
    cor_principal = models.CharField(
        "Cor principal (hexadecimal)", max_length=7, default="#c62828",
        help_text="Cor do topo/botões do site. Ex.: #c62828 (vermelho).")
    logo_url = models.URLField(
        "URL da logo (opcional)", blank=True,
        help_text="Endereço de uma imagem da logo na internet. "
                  "Vazio usa o ícone 🍕 com o nome da pizzaria.")

    class Meta:
        verbose_name = "Configuração da pizzaria"
        verbose_name_plural = "Configuração da pizzaria"

    def __str__(self):
        return self.nome

    def save(self, *args, **kwargs):
        # Registro único: sempre pk=1, nunca cria uma segunda configuração.
        self.pk = 1
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        # A configuração não é apagada; edite os valores no painel.
        pass

    @classmethod
    def atual(cls):
        """Configuração vigente, criada com os padrões na primeira vez."""
        config, _criada = cls.objects.get_or_create(pk=1)
        return config

    @property
    def whatsapp_link(self):
        """Link wa.me só com dígitos (com 55 do Brasil se faltar)."""
        digitos = "".join(c for c in self.whatsapp if c.isdigit())
        if not digitos:
            return ""
        if len(digitos) <= 11:
            digitos = "55" + digitos
        return f"https://wa.me/{digitos}"
