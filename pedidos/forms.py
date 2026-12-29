from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User

from .models import Adicional, Borda, Cupom, PerfilCliente, Produto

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
    class Meta:
        model = Produto
        fields = ["nome", "tipo", "categoria", "descricao", "preco", "preco_promocional",
                  "ativo", "destaque", "emoji", "imagem_url"]
        widgets = {
            "nome": forms.TextInput(attrs=CLASSE),
            "tipo": forms.Select(attrs={"class": "form-select"}),
            "categoria": forms.Select(attrs={"class": "form-select"}),
            "descricao": forms.Textarea(attrs={**CLASSE, "rows": 3}),
            "preco": forms.NumberInput(attrs={**CLASSE, "step": "0.01", "min": "0"}),
            "preco_promocional": forms.NumberInput(attrs={**CLASSE, "step": "0.01", "min": "0"}),
            "emoji": forms.TextInput(attrs=CLASSE),
            "imagem_url": forms.URLInput(attrs=CLASSE),
        }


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
