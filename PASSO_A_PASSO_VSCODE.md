# Passo a passo — Rodar o Meu Pedido no Visual Studio Code (Windows)

Siga os passos na ordem. Ao final, o site da pizzaria estará rodando no seu
computador, em **http://127.0.0.1:8000/**.

---

## 1. Instalar o Python (se ainda não tiver)

1. Acesse <https://www.python.org/downloads/> e baixe o Python 3.12 (ou mais novo).
2. Ao instalar, **marque a caixa “Add python.exe to PATH”** na primeira tela.
3. Para conferir, abra o PowerShell e digite:

   ```powershell
   python --version
   ```

   Deve aparecer algo como `Python 3.12.x`.

## 2. Instalar o Visual Studio Code (se ainda não tiver)

1. Baixe em <https://code.visualstudio.com/> e instale normalmente.
2. (Opcional, recomendado) Dentro do VS Code, instale a extensão **Python**
   da Microsoft: ícone de extensões na lateral → buscar “Python” → Instalar.

## 3. Abrir a pasta do projeto no VS Code

1. Descompacte o arquivo `MeuPedido.zip` em uma pasta fácil, por exemplo
   `Documentos`.
2. Abra o VS Code → menu **Arquivo → Abrir Pasta...** (File → Open Folder).
3. Selecione a pasta **`MeuPedido`** (a que contém o arquivo `manage.py`).

## 4. Abrir o terminal dentro do VS Code

Menu **Terminal → Novo Terminal** (ou aperte `` Ctrl + ` ``).
O terminal que abre embaixo é o PowerShell, já dentro da pasta do projeto.

## 5. Criar o ambiente virtual (venv)

No terminal do VS Code, digite e aperte Enter:

```powershell
python -m venv .venv
```

Isso cria a pasta `.venv` com um Python isolado só para este projeto.

## 6. Ativar o ambiente virtual

```powershell
.venv\Scripts\Activate.ps1
```

Se aparecer um erro dizendo que a **execução de scripts está desabilitada**
(ExecutionPolicy), rode este comando uma única vez e depois repita o de cima:

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

Quando der certo, o terminal mostra `(.venv)` no início da linha.

> Dica: se o VS Code perguntar se quer usar o interpretador da `.venv`,
> clique em **Sim/Yes**. Se não perguntar, aperte `Ctrl+Shift+P`, digite
> “Python: Select Interpreter” e escolha o que tem `.venv` no caminho.

## 7. Instalar as dependências (Django)

```powershell
pip install -r requirements.txt
```

## 8. Criar/atualizar o banco de dados

```powershell
python manage.py migrate
```

> O projeto já vem com o banco `db.sqlite3` populado. Rodar o `migrate` não
> apaga nada — ele só garante que as tabelas estão atualizadas. Se você apagar
> o `db.sqlite3`, este comando recria o banco do zero (vazio).

## 9. Popular o cardápio e os usuários de demonstração

```powershell
python manage.py seed
```

Cria pizzas e batatas (tamanhos P, M e G com preço próprio), bebidas,
acompanhamentos, bordas, adicionais, cupons
(`BEMVINDO10`, `PIZZA20`), as **12 mesas do salão**, os usuários de
demonstração (admin, garçom, cozinha, caixa e cliente), pedidos de exemplo
e mesas de exemplo (mesa 3 ocupada e mesa 7 aguardando conta).
Pode rodar de novo sem duplicar.

> **Atualizando uma cópia antiga?** Não apague o `db.sqlite3`. Substitua os
> arquivos do projeto e rode `python manage.py migrate` e depois
> `python manage.py seed`: mesas/contas/funcionários e os **preços P, M e
> G das pizzas e batatas** são criados **sem apagar seus pedidos**, e os
> logins `garcom` e `caixa` passam a existir. Para mudar o preço de um
> tamanho, entre como `admin` em **Painel → Produtos → Editar** e altere
> **Preço P / Preço M / Preço G**. No salão, o ícone da mesa fica
> **verde quando livre** e **vermelho quando ocupada**.

## 10. (Opcional) Criar seu próprio usuário administrador

```powershell
python manage.py createsuperuser
```

Informe usuário, e-mail e senha quando for pedido. (Os usuários de
demonstração do passo 9 já funcionam; este passo é só se você quiser o seu.)

## 11. Iniciar o servidor

```powershell
python manage.py runserver
```

Vai aparecer uma mensagem parecida com:

```
Starting development server at http://127.0.0.1:8000/
```

**Não feche esse terminal** enquanto estiver usando o site.

## 12. Abrir o site no navegador

Abra **http://127.0.0.1:8000/** e teste:

| Endereço                              | O que é                          |
|---------------------------------------|----------------------------------|
| http://127.0.0.1:8000/                | Página inicial                   |
| http://127.0.0.1:8000/cardapio/       | Cardápio digital                 |
| http://127.0.0.1:8000/entrar/         | Login                            |
| http://127.0.0.1:8000/painel/         | Painel administrativo (admin/caixa) |
| http://127.0.0.1:8000/painel/funcionarios/ | Cadastro de funcionários (admin) |
| http://127.0.0.1:8000/painel/mesas/   | Mesas e contas do salão          |
| http://127.0.0.1:8000/salao/          | Salão: mapa de mesas (garçom)    |
| http://127.0.0.1:8000/cozinha/        | Área da cozinha                  |
| http://127.0.0.1:8000/admin-django/   | Django Admin (técnico)           |

### Logins de demonstração (só para uso local)

| Usuário   | Senha        | Acesso                        |
|-----------|--------------|-------------------------------|
| `admin`   | `admin123`   | Painel administrativo completo |
| `garcom`  | `garcom123`  | Salão: mesas e pedidos         |
| `cozinha` | `cozinha123` | Cozinha/atendimento            |
| `caixa`   | `caixa123`   | Painel + salão                 |
| `cliente` | `cliente123` | Cliente (com pedidos exemplo)  |

Cada funcionário entra direto na área do cargo dele. Para testar o salão:
entre como `garcom`, abra uma mesa livre, lance um pedido, veja ele cair na
cozinha como “Salão · Mesa X”, imprima a comanda e a conta e feche a mesa
com o pagamento. A impressão abre a janela do navegador em formato de
bobina 80mm — escolha sua impressora térmica ou uma comum.

## 13. Parar o servidor

Clique no terminal do VS Code e aperte **`Ctrl + C`**.
Para sair do ambiente virtual depois: `deactivate`.

Na próxima vez que for usar, basta abrir a pasta no VS Code, ativar a venv
(passo 6) e rodar `python manage.py runserver` (passo 11).

---

## Erros comuns e soluções

- **`python` não é reconhecido** → o Python não foi instalado com a opção
  “Add python.exe to PATH”. Reinstale marcando essa caixa (passo 1) ou tente
  o comando `py` no lugar de `python`.
- **Erro de ExecutionPolicy ao ativar a venv** → rode
  `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` (passo 6) e tente de novo.
- **`ModuleNotFoundError: No module named 'django'`** → a venv não está ativa
  (falta o `(.venv)` no terminal) ou o passo 7 não foi executado. Ative a venv
  e rode `pip install -r requirements.txt`.
- **`That port is already in use` / porta 8000 ocupada** → já há um servidor
  rodando. Pare o outro com `Ctrl + C` ou use outra porta:
  `python manage.py runserver 8001` e abra http://127.0.0.1:8001/.
- **Página sem estilo / Bootstrap não carregou** → confira sua internet (o
  Bootstrap vem de CDN). Mesmo sem internet, o visual próprio do projeto
  (`estilo.css`) mantém as telas utilizáveis.
- **Quero começar do zero** → pare o servidor, apague o arquivo `db.sqlite3`,
  rode `python manage.py migrate` e depois `python manage.py seed`.
- **Esqueci a senha do admin demo** → rode `python manage.py seed` de novo
  (não redefine senha existente) ou crie outro admin com
  `python manage.py createsuperuser`.

## Testes automatizados (opcional)

```powershell
python manage.py test
```

Roda a suíte de testes do projeto (cardápio, carrinho, cupom, checkout,
permissões, cozinha, painel, garçom/mesas, funcionários, impressão,
relatórios, tamanhos P/M/G de pizzas e batatas e ícones de mesa).
