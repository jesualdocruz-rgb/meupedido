import re

from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User

from .models import (Adicional, Borda, ConfiguracaoPizzaria, Cupom,
                     PerfilCliente, Produto)

CLASSE = {"class": "form-control"}


class CadastroForm(UserCreationForm):
    first_name = forms.CharField(label="Nome completo", widget=forms.TextInput(attrs=CLASSE))
    email = forms.EmailField(label="E-mail", widget=forms.EmailInput(attrs=CLASSE))
    telefone = forms.CharField(label="Telefone/WhatsApp", required=False, widget=forms.TextInput(attrs=CLASSE))

    class Meta:
        model = User
        fields = ["first_name", "username", "email", "telefone", "password1", "password2"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for campo in self.fields.values():
            campo.widget.attrs.setdefault("class", "form-control")

    def save(self, commit=True):
        usuario = super().save(commit=commit)
        if commit:
            PerfilCliente.objects.update_or_create(
                usuario=usuario, defaults={"telefone": self.cleaned_data.get("telefone", "")}
            )
        return usuario


class PerfilForm(forms.ModelForm):
    class Meta:
        model = PerfilCliente
        fields = ["telefone", "rua", "numero", "bairro", "cidade", "cep", "complemento", "referencia"]
        widgets = {f: forms.TextInput(attrs=CLASSE) for f in fields}
        labels = {
            "telefone": "Telefone/WhatsApp", "rua": "Rua", "numero": "Número",
            "bairro": "Bairro", "cidade": "Cidade", "cep": "CEP",
            "complemento": "Complemento", "referencia": "Ponto de referência",
        }


class ProdutoForm(forms.ModelForm):
    """Produto do painel. Pizza e batata exigem preço P, M e G (> 0);

    os demais produtos usam só o preço único."""

    # Para pizza/batata o preço de referência vem do tamanho M (clean()).
    preco = forms.DecimalField(
        label="Preço (único, ou tamanho M se pizza/batata)", required=False,
        min_value=0, decimal_places=2,
        widget=forms.NumberInput(attrs={**CLASSE, "step": "0.01", "min": "0"}))

    class Meta:
        model = Produto
        fields = ["nome", "tipo", "categoria", "descricao", "preco",
                  "preco_p", "preco_m", "preco_g", "preco_promocional",
                  "ativo", "destaque", "emoji", "imagem", "imagem_url"]
        widgets = {
            "nome": forms.TextInput(attrs=CLASSE),
            "tipo": forms.Select(attrs={"class": "form-select"}),
            "categoria": forms.Select(attrs={"class": "form-select"}),
            "descricao": forms.Textarea(attrs={**CLASSE, "rows": 3}),
            "preco": forms.NumberInput(attrs={**CLASSE, "step": "0.01", "min": "0"}),
            "preco_p": forms.NumberInput(attrs={**CLASSE, "step": "0.01", "min": "0"}),
            "preco_m": forms.NumberInput(attrs={**CLASSE, "step": "0.01", "min": "0"}),
            "preco_g": forms.NumberInput(attrs={**CLASSE, "step": "0.01", "min": "0"}),
            "preco_promocional": forms.NumberInput(attrs={**CLASSE, "step": "0.01", "min": "0"}),
            "emoji": forms.TextInput(attrs=CLASSE),
            "imagem": forms.TextInput(attrs=CLASSE),
            "imagem_url": forms.URLInput(attrs=CLASSE),
        }
        help_texts = {
            "preco": "Preço único (bebida/acompanhamento). Para pizza/batata, "
                     "preencha os preços P, M e G abaixo.",
            "preco_p": "Só para pizza e batata.",
            "preco_m": "Só para pizza e batata.",
            "preco_g": "Só para pizza e batata.",
            "preco_promocional": "Opcional. Para pizza/batata, vale para o tamanho M.",
            "imagem": "Foto de exemplo: nome do arquivo em "
                      "pedidos/static/pedidos/imagens/ (ex.: pizza-calabresa.svg; "
                      "também aceita .jpg da mesma pasta). "
                      "Vazio usa a foto genérica da categoria.",
            "imagem_url": "Opcional. Se preencher, esta URL aparece no lugar "
                          "da foto de exemplo.",
        }

    def clean(self):
        dados = super().clean()
        tipo = dados.get("tipo")
        if tipo in Produto.TIPOS_COM_TAMANHO:
            for campo, rotulo in (("preco_p", "P"), ("preco_m", "M"), ("preco_g", "G")):
                valor = dados.get(campo)
                if valor is None or valor <= 0:
                    self.add_error(
                        campo,
                        f"Informe o preço do tamanho {rotulo} (maior que zero) "
                        "para pizza/batata.")
            # O preço de referência acompanha o tamanho M.
            if dados.get("preco_m"):
                dados["preco"] = dados["preco_m"]
            promo = dados.get("preco_promocional")
            if promo and dados.get("preco_m") and promo >= dados["preco_m"]:
                self.add_error(
                    "preco_promocional",
                    "O preço promocional precisa ser menor que o preço M.")
        else:
            preco = dados.get("preco")
            if preco is None or preco <= 0:
                self.add_error("preco", "Informe o preço (maior que zero).")
            # Sem tamanhos: limpa os preços P/M/G para não confundir.
            dados["preco_p"] = dados["preco_m"] = dados["preco_g"] = None
        return dados


class BordaForm(forms.ModelForm):
    class Meta:
        model = Borda
        fields = ["nome", "preco", "ativo"]
        widgets = {"nome": forms.TextInput(attrs=CLASSE),
                   "preco": forms.NumberInput(attrs={**CLASSE, "step": "0.01", "min": "0"})}


class AdicionalForm(forms.ModelForm):
    class Meta:
        model = Adicional
        fields = ["nome", "preco", "ativo"]
        widgets = {"nome": forms.TextInput(attrs=CLASSE),
                   "preco": forms.NumberInput(attrs={**CLASSE, "step": "0.01", "min": "0"})}


class CupomForm(forms.ModelForm):
    class Meta:
        model = Cupom
        fields = ["codigo", "percentual", "ativo", "valido_ate"]
        widgets = {"codigo": forms.TextInput(attrs=CLASSE),
                   "percentual": forms.NumberInput(attrs={**CLASSE, "min": "1", "max": "90"}),
                   "valido_ate": forms.DateInput(attrs={**CLASSE, "type": "date"})}


class FuncionarioForm(forms.Form):
    """Cadastro/edição de funcionário no painel (User + grupo do cargo)."""

    nome = forms.CharField(label="Nome completo", max_length=150,
                           widget=forms.TextInput(attrs=CLASSE))
    username = forms.CharField(label="Usuário de login", max_length=150,
                               widget=forms.TextInput(attrs=CLASSE))
    email = forms.EmailField(label="E-mail (opcional)", required=False,
                             widget=forms.EmailInput(attrs=CLASSE))
    telefone = forms.CharField(label="Telefone (opcional)", required=False, max_length=20,
                               widget=forms.TextInput(attrs=CLASSE))
    cargo = forms.ChoiceField(
        label="Cargo", choices=[
            ("garcom", "Garçom"), ("cozinha", "Cozinha"),
            ("caixa", "Caixa"), ("administrador", "Administrador"),
        ], widget=forms.Select(attrs={"class": "form-select"}))
    senha = forms.CharField(
        label="Senha", required=False,
        widget=forms.PasswordInput(attrs=CLASSE, render_value=False),
        help_text="Na edição, deixe em branco para manter a senha atual.")
    ativo = forms.BooleanField(label="Funcionário ativo (pode entrar no sistema)",
                               required=False, initial=True)

    def __init__(self, *args, funcionario=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.funcionario = funcionario
        if funcionario is None:
            self.fields["senha"].required = True
            self.fields["senha"].help_text = "Mínimo de 6 caracteres."

    def clean_username(self):
        username = self.cleaned_data["username"].strip()
        qs = User.objects.filter(username__iexact=username)
        if self.funcionario is not None:
            qs = qs.exclude(pk=self.funcionario.pk)
        if qs.exists():
            raise forms.ValidationError("Já existe um usuário com esse login. Escolha outro.")
        return username

    def clean_senha(self):
        senha = self.cleaned_data.get("senha", "")
        if senha and len(senha) < 6:
            raise forms.ValidationError("A senha precisa ter pelo menos 6 caracteres.")
        return senha


class ConfiguracaoPizzariaForm(forms.ModelForm):
    """Dados da pizzaria do cliente (Painel → Configuração da pizzaria)."""

    class Meta:
        model = ConfiguracaoPizzaria
        fields = ["nome", "slogan", "whatsapp", "telefone", "endereco",
                  "taxa_entrega", "pedido_minimo", "horario_funcionamento",
                  "cor_principal", "logo_url"]
        widgets = {
            "nome": forms.TextInput(attrs=CLASSE),
            "slogan": forms.TextInput(attrs=CLASSE),
            "whatsapp": forms.TextInput(attrs={**CLASSE, "placeholder": "(86) 99999-0000"}),
            "telefone": forms.TextInput(attrs=CLASSE),
            "endereco": forms.TextInput(attrs=CLASSE),
            "taxa_entrega": forms.NumberInput(attrs={**CLASSE, "step": "0.01", "min": "0"}),
            "pedido_minimo": forms.NumberInput(attrs={**CLASSE, "step": "0.01", "min": "0"}),
            "horario_funcionamento": forms.TextInput(attrs=CLASSE),
            "cor_principal": forms.TextInput(attrs={"type": "color",
                                                    "style": "width:90px;height:44px;padding:2px"}),
            "logo_url": forms.URLInput(attrs=CLASSE),
        }

    def clean_cor_principal(self):
        cor = (self.cleaned_data.get("cor_principal") or "").strip()
        if not re.fullmatch(r"#[0-9a-fA-F]{6}", cor):
            raise forms.ValidationError("Use uma cor hexadecimal, ex.: #c62828.")
        return cor.lower()

    def clean_taxa_entrega(self):
        valor = self.cleaned_data["taxa_entrega"]
        if valor < 0:
            raise forms.ValidationError("A taxa de entrega não pode ser negativa.")
        return valor

    def clean_pedido_minimo(self):
        valor = self.cleaned_data["pedido_minimo"]
        if valor < 0:
            raise forms.ValidationError("O pedido mínimo não pode ser negativo.")
        return valor
