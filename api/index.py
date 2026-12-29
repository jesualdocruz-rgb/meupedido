"""Ponto de entrada do Meu Pedido na Vercel (função Python serverless).

A Vercel detecta ``api/index.py`` como função e carrega o objeto WSGI
``app`` (o Django). Todas as rotas são direcionadas para cá pelo
``vercel.json``.

Banco de dados: na Vercel o sistema de arquivos do projeto é somente
leitura, então o SQLite fica em ``/tmp`` (ver ``meupedido/settings.py``).
Na inicialização a frio (cold start), se o banco estiver vazio, rodamos
as migrações e o seed de demonstração para o cardápio e os logins demo
existirem online. Atenção: esse banco é efêmero — dados criados online
podem ser apagados quando a instância reinicia. É uma demonstração;
para produção de verdade, use PostgreSQL (ver README).
"""

import os
import sys
import traceback
from pathlib import Path

_RAIZ = Path(__file__).resolve().parent.parent
if str(_RAIZ) not in sys.path:
    sys.path.insert(0, str(_RAIZ))

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "meupedido.settings")

from django.core.wsgi import get_wsgi_application  # noqa: E402

app = get_wsgi_application()
application = app


def _preparar_banco_demo():
    """Migra e popula o banco efêmero se ele estiver vazio."""
    from django.core.management import call_command

    call_command("migrate", run_syncdb=True, verbosity=0)
    from pedidos.models import Produto

    if not Produto.objects.exists():
        call_command("seed", verbosity=0)


try:
    _preparar_banco_demo()
except Exception:  # não derruba a função; o erro fica nos logs da Vercel
    traceback.print_exc()

__all__ = ["app", "application"]
