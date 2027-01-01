"""Segurança do primeiro cliente: senhas de demonstração.

Os usuários demo (admin/garcom/cozinha/caixa/cliente) têm senhas públicas,
documentadas no README, só para a demonstração local. Antes de atender um
cliente real elas precisam ser trocadas ou os usuários desativados
(comando ``preparar_cliente``). Aqui fica a detecção usada no aviso do
painel — sem nunca exibir senha nenhuma.
"""
import hashlib

from django.contrib.auth.models import User
from django.core.cache import cache

# Usuário demo -> senha pública de demonstração (a mesma do seed/README).
SENHAS_DEMO = {
    "admin": "admin123",
    "garcom": "garcom123",
    "cozinha": "cozinha123",
    "caixa": "caixa123",
    "cliente": "cliente123",
}
USUARIOS_DEMO = tuple(SENHAS_DEMO)


def usuarios_demo_com_senha_padrao():
    """Nomes dos usuários demo ATIVOS ainda com a senha pública padrão.

    Lista vazia = seguro (senhas trocadas ou usuários desativados).
    O resultado fica em cache por 1 minuto, invalidado quando qualquer
    hash de senha/estado dos usuários demo muda (a chave inclui os hashes).
    """
    usuarios = list(User.objects.filter(username__in=USUARIOS_DEMO, is_active=True))
    if not usuarios:
        return []
    impressao = "|".join(
        f"{u.username}:{u.password}"
        for u in sorted(usuarios, key=lambda u: u.username))
    chave = "senhas_demo:" + hashlib.sha256(impressao.encode()).hexdigest()
    resultado = cache.get(chave)
    if resultado is None:
        resultado = [u.username for u in usuarios
                     if u.check_password(SENHAS_DEMO[u.username])]
        cache.set(chave, resultado, 60)
    return resultado
