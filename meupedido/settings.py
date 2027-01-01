"""Configurações do projeto Meu Pedido (Django 5.2 LTS).

Produção (cliente real): defina as variáveis de ambiente SECRET_KEY,
DJANGO_DEBUG=0, DATABASE_URL (PostgreSQL permanente), ALLOWED_HOSTS e
CSRF_TRUSTED_ORIGINS com o domínio do cliente, e MEU_PEDIDO_DEMO=0 para
não criar usuários/pedidos de demonstração. Detalhes no README e no
GUIA_PRIMEIRO_CLIENTE.md. Nenhum segredo fica no código.
"""
import os
from pathlib import Path
from urllib.parse import parse_qsl, unquote, urlparse

BASE_DIR = Path(__file__).resolve().parent.parent

# Em produção, defina SECRET_KEY e DJANGO_DEBUG=0 nas variáveis de ambiente.
SECRET_KEY = os.environ.get(
    "SECRET_KEY",
    "django-insecure-chave-apenas-para-desenvolvimento-local-troque-em-producao",
)
# Na Vercel (variável VERCEL presente) o padrão é produção: DEBUG desligado.
NA_VERCEL = bool(os.environ.get("VERCEL"))
DEBUG = os.environ.get("DJANGO_DEBUG", "0" if NA_VERCEL else "1") == "1"
ALLOWED_HOSTS = os.environ.get(
    "ALLOWED_HOSTS", "127.0.0.1,localhost,.vercel.app").split(",")
CSRF_TRUSTED_ORIGINS = [
    origem.strip()
    for origem in os.environ.get(
        "CSRF_TRUSTED_ORIGINS", "https://*.vercel.app").split(",")
    if origem.strip()
]
if NA_VERCEL:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "pedidos",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    # WhiteNoise serve os arquivos estáticos (CSS) em produção/Vercel.
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "meupedido.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "pedidos.context_processors.carrinho_resumo",
            ],
        },
    },
]

WSGI_APPLICATION = "meupedido.wsgi.application"

# Banco de dados:
# 1) DATABASE_URL (PostgreSQL permanente do cliente real) — tem prioridade.
#    Formato: postgresql://usuario:senha@host:5432/banco?sslmode=require
#    (a maioria dos provedores entrega essa URL pronta; exige psycopg,
#    já listado no requirements.txt.)
# 2) Variáveis PG* (PGHOST, PGDATABASE, PGUSER, PGPASSWORD, PGPORT,
#    PGSSLMODE) ou o formato antigo DB_ENGINE=postgresql + DB_*.
# 3) Sem nada disso: SQLite local (db.sqlite3) para rodar no VS Code;
#    na Vercel, SQLite efêmero em /tmp só para demonstração.
def _config_postgres(nome, usuario, senha, host, porta, opcoes=None):
    config = {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": nome, "USER": usuario, "PASSWORD": senha,
        "HOST": host, "PORT": str(porta or "5432"),
        "CONN_MAX_AGE": 600, "CONN_HEALTH_CHECKS": True,
    }
    if opcoes:
        config["OPTIONS"] = opcoes
    return config


def database_from_url(url):
    """Converte DATABASE_URL (postgres/postgresql) em config do Django."""
    partes = urlparse(url)
    if partes.scheme not in ("postgres", "postgresql"):
        raise ValueError(
            "DATABASE_URL deve começar com postgresql:// (PostgreSQL).")
    opcoes = dict(parse_qsl(partes.query))
    return _config_postgres(
        nome=unquote(partes.path.lstrip("/")),
        usuario=unquote(partes.username or ""),
        senha=unquote(partes.password or ""),
        host=partes.hostname or "localhost",
        porta=partes.port or 5432,
        opcoes=opcoes or None,
    )


DATABASE_URL = os.environ.get("DATABASE_URL", "").strip()
if DATABASE_URL:
    DATABASES = {"default": database_from_url(DATABASE_URL)}
elif os.environ.get("PGHOST") or os.environ.get("PGDATABASE"):
    _opcoes = {"sslmode": os.environ["PGSSLMODE"]} if os.environ.get("PGSSLMODE") else None
    DATABASES = {"default": _config_postgres(
        nome=os.environ.get("PGDATABASE", "meupedido"),
        usuario=os.environ.get("PGUSER", "postgres"),
        senha=os.environ.get("PGPASSWORD", ""),
        host=os.environ.get("PGHOST", "localhost"),
        porta=os.environ.get("PGPORT", "5432"),
        opcoes=_opcoes,
    )}
elif os.environ.get("DB_ENGINE") == "postgresql":
    DATABASES = {"default": _config_postgres(
        nome=os.environ.get("DB_NAME", "meupedido"),
        usuario=os.environ.get("DB_USER", "postgres"),
        senha=os.environ.get("DB_PASSWORD", ""),
        host=os.environ.get("DB_HOST", "localhost"),
        porta=os.environ.get("DB_PORT", "5432"),
    )}
else:
    # Local: db.sqlite3 na pasta do projeto. Na Vercel o projeto é somente
    # leitura, então o SQLite vai para /tmp (banco de demonstração efêmero:
    # pode resetar quando a instância reinicia — ver api/index.py).
    _sqlite = os.environ.get("SQLITE_PATH") or (
        "/tmp/meupedido.sqlite3" if NA_VERCEL else str(BASE_DIR / "db.sqlite3"))
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": _sqlite,
        }
    }

# Modo demonstração: cria usuários demo (senhas públicas) e pedidos de
# exemplo no seed. Padrão: ligado no uso local/demo Vercel, DESLIGADO
# quando há DATABASE_URL (cliente real). Force com MEU_PEDIDO_DEMO=1/0.
MEU_PEDIDO_DEMO = os.environ.get(
    "MEU_PEDIDO_DEMO", "0" if DATABASE_URL else "1") == "1"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "pt-br"
TIME_ZONE = "America/Fortaleza"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
# Sem collectstatic na Vercel: o WhiteNoise encontra os estáticos nas apps.
WHITENOISE_USE_FINDERS = True

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "home"
LOGOUT_REDIRECT_URL = "home"

# Taxa de entrega padrão (R$) — valor inicial da configuração da pizzaria
# (depois disso, quem manda é Painel → Configuração da pizzaria).
TAXA_ENTREGA = "7.00"
