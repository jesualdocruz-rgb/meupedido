"""Backup/exportação simples dos dados principais.

Uso:
    python manage.py exportar_dados
    python manage.py exportar_dados --formato json --saida backup.json
    python manage.py exportar_dados --formato csv --saida pasta-backup

JSON: um arquivo com configuração, produtos, bordas, adicionais, cupons,
mesas, clientes, pedidos (com itens) e contas de mesa.
CSV: uma pasta com um .csv por tabela (produtos, clientes, pedidos,
itens_pedido, contas_mesa). Senhas NUNCA são exportadas.
Guarde o arquivo fora do servidor (ex.: Google Drive) — é o backup do cliente.
"""
import csv
import json
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from pedidos.models import (Adicional, Borda, ConfiguracaoPizzaria, ContaMesa,
                            Cupom, ItemPedido, Mesa, Pedido, Produto)


def _valor(valor):
    if isinstance(valor, Decimal):
        return str(valor)
    if isinstance(valor, datetime):
        return valor.isoformat()
    return valor


def _linha(objeto, campos):
    return {campo: _valor(getattr(objeto, campo)) for campo in campos}


def coletar():
    config = ConfiguracaoPizzaria.atual()
    dados = {
        "exportado_em": timezone.now().isoformat(),
        "configuracao_pizzaria": _linha(config, [
            "nome", "slogan", "whatsapp", "telefone", "endereco",
            "taxa_entrega", "pedido_minimo", "horario_funcionamento",
            "cor_principal", "logo_url"]),
        "produtos": [_linha(p, ["id", "nome", "tipo", "descricao", "preco",
                                "preco_p", "preco_m", "preco_g",
                                "preco_promocional", "ativo", "destaque",
                                "imagem", "imagem_url"])
                     for p in Produto.objects.all()],
        "bordas": [_linha(b, ["id", "nome", "preco", "ativo"])
                   for b in Borda.objects.all()],
        "adicionais": [_linha(a, ["id", "nome", "preco", "ativo"])
                       for a in Adicional.objects.all()],
        "cupons": [_linha(c, ["id", "codigo", "percentual", "ativo"])
                   for c in Cupom.objects.all()],
        "mesas": [_linha(m, ["id", "numero", "capacidade", "ativa"])
                  for m in Mesa.objects.all()],
        # Clientes sem senha/hash: só identificação e contato.
        "clientes": [{
            "id": u.id, "username": u.username, "nome": u.first_name,
            "email": u.email, "ativo": u.is_active,
            "telefone": getattr(getattr(u, "perfil", None), "telefone", ""),
            "cadastrado_em": u.date_joined.isoformat(),
        } for u in User.objects.select_related("perfil").all()],
        "pedidos": [],
        "contas_mesa": [_linha(c, ["id", "mesa_id", "cliente_nome",
                                   "numero_pessoas", "status", "aberta_em",
                                   "fechada_em", "forma_pagamento", "total",
                                   "desconto"])
                        for c in ContaMesa.objects.all()],
    }
    for pedido in Pedido.objects.prefetch_related("itens").all():
        linha = _linha(pedido, ["id", "cliente_id", "origem", "conta_id",
                                "status", "modalidade", "endereco_entrega",
                                "telefone", "forma_pagamento", "cupom_codigo",
                                "subtotal", "desconto", "taxa_entrega", "total",
                                "criado_em"])
        linha["itens"] = [_linha(i, ["nome", "tipo", "tamanho", "borda",
                                     "adicionais", "observacao",
                                     "preco_unitario", "quantidade"])
                          for i in pedido.itens.all()]
        dados["pedidos"].append(linha)
    return dados


class Command(BaseCommand):
    help = "Exporta produtos, clientes, pedidos e contas em JSON ou CSV (backup)."

    def add_arguments(self, parser):
        parser.add_argument("--formato", choices=["json", "csv"], default="json")
        parser.add_argument("--saida", default="",
                            help="Arquivo (json) ou pasta (csv) de destino.")

    def handle(self, *args, **options):
        dados = coletar()
        carimbo = timezone.localtime().strftime("%Y%m%d-%H%M%S")
        if options["formato"] == "json":
            destino = Path(options["saida"] or f"backup-meupedido-{carimbo}.json")
            if destino.is_dir():
                destino = destino / f"backup-meupedido-{carimbo}.json"
            destino.parent.mkdir(parents=True, exist_ok=True)
            destino.write_text(
                json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")
            self.stdout.write(self.style.SUCCESS(
                f"Backup JSON salvo em {destino} "
                f"({len(dados['produtos'])} produtos, {len(dados['pedidos'])} pedidos, "
                f"{len(dados['clientes'])} usuários, "
                f"{len(dados['contas_mesa'])} contas de mesa; sem senhas)."))
            return

        pasta = Path(options["saida"] or f"backup-meupedido-{carimbo}")
        pasta.mkdir(parents=True, exist_ok=True)
        tabelas = {
            "produtos": dados["produtos"],
            "clientes": dados["clientes"],
            "pedidos": [{k: v for k, v in p.items() if k != "itens"}
                        for p in dados["pedidos"]],
            "itens_pedido": [
                {"pedido_id": p["id"], **item}
                for p in dados["pedidos"] for item in p["itens"]],
            "contas_mesa": dados["contas_mesa"],
        }
        for nome, linhas in tabelas.items():
            caminho = pasta / f"{nome}.csv"
            campos = list(linhas[0].keys()) if linhas else ["id"]
            with caminho.open("w", newline="", encoding="utf-8-sig") as arquivo:
                escritor = csv.DictWriter(arquivo, fieldnames=campos)
                escritor.writeheader()
                escritor.writerows(linhas)
        (pasta / "configuracao_pizzaria.json").write_text(
            json.dumps(dados["configuracao_pizzaria"], ensure_ascii=False, indent=2),
            encoding="utf-8")
        self.stdout.write(self.style.SUCCESS(
            f"Backup CSV salvo em {pasta}/ "
            f"({', '.join(tabelas)} + configuracao_pizzaria.json; sem senhas)."))
