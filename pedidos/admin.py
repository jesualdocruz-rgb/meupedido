from django.contrib import admin

from .models import Adicional, Borda, Categoria, Cupom, ItemPedido, Pedido, PerfilCliente, Produto


@admin.register(Categoria)
class CategoriaAdmin(admin.ModelAdmin):
    list_display = ["nome", "ordem"]


@admin.register(Produto)
class ProdutoAdmin(admin.ModelAdmin):
    list_display = ["nome", "tipo", "categoria", "preco", "preco_promocional", "ativo", "destaque"]
    list_filter = ["tipo", "ativo", "categoria"]
    search_fields = ["nome"]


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
    list_display = ["id", "cliente", "status", "modalidade", "total", "criado_em"]
    list_filter = ["status", "modalidade", "forma_pagamento"]
    inlines = [ItemInline]
