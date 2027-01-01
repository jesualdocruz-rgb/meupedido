from django.contrib import admin
from django.templatetags.static import static
from django.utils.html import format_html

from .models import (Adicional, Borda, Categoria, ConfiguracaoPizzaria, ContaMesa,
                     Cupom, ItemPedido, Mesa,
                     Pedido, PerfilCliente, PerfilFuncionario, Produto)


@admin.register(Categoria)
class CategoriaAdmin(admin.ModelAdmin):
    list_display = ["nome", "ordem"]


@admin.register(Produto)
class ProdutoAdmin(admin.ModelAdmin):
    list_display = ["miniatura", "nome", "tipo", "categoria", "preco", "preco_p", "preco_m", "preco_g",
                    "preco_promocional", "ativo", "destaque"]
    list_filter = ["tipo", "ativo", "categoria"]
    search_fields = ["nome"]

    @admin.display(description="Foto")
    def miniatura(self, obj):
        src = obj.imagem_url or static(obj.imagem_arquivo)
        return format_html(
            '<img src="{}" alt="{}" style="width:48px;height:48px;'
            'object-fit:cover;border-radius:8px">', src, obj.imagem_alt)


@admin.register(Borda)
class BordaAdmin(admin.ModelAdmin):
    list_display = ["nome", "preco", "ativo"]


@admin.register(Adicional)
class AdicionalAdmin(admin.ModelAdmin):
    list_display = ["nome", "preco", "ativo"]


@admin.register(Cupom)
class CupomAdmin(admin.ModelAdmin):
    list_display = ["codigo", "percentual", "ativo", "valido_ate"]


@admin.register(PerfilCliente)
class PerfilAdmin(admin.ModelAdmin):
    list_display = ["usuario", "telefone", "bairro", "cidade"]


class ItemInline(admin.TabularInline):
    model = ItemPedido
    extra = 0
    readonly_fields = ["nome", "tamanho", "borda", "adicionais", "preco_unitario", "quantidade"]


@admin.register(Pedido)
class PedidoAdmin(admin.ModelAdmin):
    list_display = ["id", "cliente", "origem", "conta", "garcom", "status", "total", "criado_em"]
    list_filter = ["status", "origem", "modalidade", "forma_pagamento"]
    inlines = [ItemInline]


@admin.register(Mesa)
class MesaAdmin(admin.ModelAdmin):
    list_display = ["numero", "capacidade", "ativa"]
    list_filter = ["ativa"]


@admin.register(ContaMesa)
class ContaMesaAdmin(admin.ModelAdmin):
    list_display = ["id", "mesa", "cliente_nome", "garcom", "status",
                    "aberta_em", "fechada_em", "total"]
    list_filter = ["status", "forma_pagamento"]
    search_fields = ["cliente_nome"]


@admin.register(PerfilFuncionario)
class PerfilFuncionarioAdmin(admin.ModelAdmin):
    list_display = ["usuario", "cargo", "telefone"]
    list_filter = ["cargo"]


@admin.register(ConfiguracaoPizzaria)
class ConfiguracaoPizzariaAdmin(admin.ModelAdmin):
    list_display = ["nome", "whatsapp", "taxa_entrega", "pedido_minimo"]

    def has_add_permission(self, request):
        # Registro único: edite o existente (ou use o painel da pizzaria).
        return not ConfiguracaoPizzaria.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False
