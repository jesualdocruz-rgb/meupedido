"""Prepara o sistema para o primeiro cliente real.

Uso:
    python manage.py preparar_cliente
    python manage.py preparar_cliente --admin-usuario dono --admin-nome "Maria"
    python manage.py preparar_cliente --apenas-verificar
    python manage.py preparar_cliente --manter-demo

O que faz:
- cria (ou atualiza) o administrador do cliente, pedindo a senha no
  terminal sem mostrar na tela (nunca passe senha como argumento);
- desativa os usuários de demonstração (admin/garcom/cozinha/caixa/cliente),
  exceto se o administrador do cliente usar o mesmo nome de um deles —
  nesse caso a senha dele é a nova, definida aqui;
- avisa se algum usuário demo continuar ativo com a senha pública padrão.
"""
import getpass
import os
import sys

from django.contrib.auth.models import Group, User
from django.core.management.base import BaseCommand, CommandError

from pedidos.models import PerfilFuncionario
from pedidos.seguranca import USUARIOS_DEMO, usuarios_demo_com_senha_padrao


class Command(BaseCommand):
    help = ("Cria o administrador do cliente e desativa os usuários de "
            "demonstração (senhas públicas) para uso real.")

    def add_arguments(self, parser):
        parser.add_argument("--admin-usuario", default="",
                            help="Usuário de login do administrador do cliente "
                                 "(perguntado no terminal se omitido).")
        parser.add_argument("--admin-nome", default="",
                            help="Nome do administrador do cliente.")
        parser.add_argument("--admin-email", default="",
                            help="E-mail do administrador do cliente (opcional).")
        parser.add_argument("--senha-env", default="",
                            help="Nome de uma variável de ambiente com a senha "
                                 "do admin (para automação; o normal é digitar "
                                 "no terminal, sem aparecer na tela).")
        parser.add_argument("--manter-demo", action="store_true",
                            help="Não desativa os usuários de demonstração "
                                 "(só para continuar demonstrando).")
        parser.add_argument("--apenas-verificar", action="store_true",
                            help="Só mostra quais usuários demo seguem ativos "
                                 "com a senha pública padrão; não altera nada.")

    def _verificar(self):
        pendentes = usuarios_demo_com_senha_padrao()
        if pendentes:
            self.stdout.write(self.style.WARNING(
                "⚠️ Usuários de demonstração ATIVOS com senha pública padrão: "
                + ", ".join(pendentes)))
        else:
            self.stdout.write(self.style.SUCCESS(
                "✅ Nenhum usuário de demonstração ativo com senha padrão."))
        return pendentes

    def handle(self, *args, **options):
        if options["apenas_verificar"]:
            self._verificar()
            return

        username = (options["admin_usuario"] or "").strip()
        if not username:
            if not sys.stdin.isatty():
                raise CommandError(
                    "Informe --admin-usuario (sem terminal interativo não dá "
                    "para perguntar).")
            username = input("Usuário de login do administrador do cliente: ").strip()
        if not username:
            raise CommandError("Usuário do administrador não informado.")

        senha = ""
        if options["senha_env"]:
            senha = os.environ.get(options["senha_env"], "")
            if not senha:
                raise CommandError(
                    f"Variável de ambiente {options['senha_env']} vazia ou inexistente.")
        elif sys.stdin.isatty():
            senha = getpass.getpass("Senha do administrador (não aparece na tela): ")
            confirmacao = getpass.getpass("Repita a senha: ")
            if senha != confirmacao:
                raise CommandError("As senhas não conferem. Nada foi alterado.")
        if len(senha) < 8:
            raise CommandError(
                "A senha do administrador precisa ter pelo menos 8 caracteres. "
                "Nada foi alterado.")

        grupo, _ = Group.objects.get_or_create(name="Administrador")
        admin, criado = User.objects.get_or_create(username=username)
        admin.first_name = options["admin_nome"] or admin.first_name or "Administrador"
        if options["admin_email"]:
            admin.email = options["admin_email"]
        admin.is_staff = admin.is_superuser = admin.is_active = True
        admin.set_password(senha)
        admin.save()
        admin.groups.set([grupo])
        PerfilFuncionario.objects.update_or_create(
            usuario=admin, defaults={"cargo": "administrador"})
        self.stdout.write(self.style.SUCCESS(
            f"{'Criado' if criado else 'Atualizado'} administrador do cliente: "
            f"{username} (senha definida, não exibida)."))

        if options["manter_demo"]:
            self.stdout.write(self.style.WARNING(
                "Usuários de demonstração MANTIDOS (--manter-demo). "
                "Não use assim com cliente real."))
        else:
            desativados = []
            for demo in User.objects.filter(username__in=USUARIOS_DEMO, is_active=True):
                if demo.pk == admin.pk:
                    continue  # é o próprio admin do cliente, já com senha nova
                demo.is_active = False
                demo.save(update_fields=["is_active"])
                desativados.append(demo.username)
            if desativados:
                self.stdout.write(
                    "Usuários de demonstração desativados: " + ", ".join(desativados))

        self._verificar()
        self.stdout.write(
            "Próximos passos: Painel → Configuração da pizzaria (nome, logo, "
            "WhatsApp, taxa), cadastrar cardápio/funcionários reais e testar "
            "um pedido completo. Guia: GUIA_PRIMEIRO_CLIENTE.md")
