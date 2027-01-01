"""Ponto de entrada do Meu Pedido na Vercel (função Python serverless).

A Vercel detecta ``api/index.py`` como função e carrega o objeto WSGI
``app`` (o Django). Todas as rotas são direcionadas para cá pelo
``vercel.json``.

Banco de dados:
- Cliente real: defina DATABASE_URL (PostgreSQL permanente) e
  MEU_PEDIDO_DEMO=0 nas variáveis da Vercel. Na inicialização a frio só
  rodamos as migrações; nenhum usuário demo é criado (o administrador do
  cliente é criado uma vez com ``preparar_cliente``/``createsuperuser``).
- Demonstração (sem DATABASE_URL): SQLite efêmero em ``/tmp``; se estiver
  vazio, migrações + seed de demonstração recriam cardápio e logins demo.
  Atenção: esse banco pode resetar quando a instância reinicia — serve
  para apresentar, não para guardar dados de cliente.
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
    """Migra sempre; popula com seed só no modo demonstração vazio."""
    from django.conf import settings
    from django.core.management import call_command

    call_command("migrate", run_syncdb=True, verbosity=0)
    if not getattr(settings, "MEU_PEDIDO_DEMO", True):
        return  # cliente real: banco permanente, sem seed de demonstração
    from pedidos.models import Produto

    if not Produto.objects.exists():
        call_command("seed", verbosity=0)


try:
    _preparar_banco_demo()
except Exception:  # não derruba a função; o erro fica nos logs da Vercel
    traceback.print_exc()

__all__ = ["app", "application"]
