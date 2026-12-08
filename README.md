# Teleprompter Flutuante

![Faixa do teleprompter no alto da tela, abaixo da webcam](docs/screenshot.webp)

Uma faixa de texto translúcida, sem bordas e **sempre por cima de tudo**, que fica no alto
da tela, logo abaixo da webcam. Você lê olhando quase para a câmera. O texto vem de um
arquivo `.txt` comum e rola sozinho, na velocidade que você escolher, ou fica parado.

Serve para lives, gravações de tela, apresentações e entrevistas por vídeo: você fala com
fluência sem que quem assiste perceba que está lendo. Com **Esconder do compartilhamento**,
a faixa fica de fora até quando você compartilha a tela no Google Meet ou no OBS.

## Sumário

- [Requisitos](#requisitos)
- [Instalação](#instalação)
- [Primeiros passos](#primeiros-passos)
- [O arquivo de texto](#o-arquivo-de-texto)
- [Controles](#controles)
- [Aparência](#aparência)
- [Esconder do compartilhamento](#esconder-do-compartilhamento)
- [Dicas para ler com naturalidade](#dicas-para-ler-com-naturalidade)
- [Configuração salva](#configuração-salva)
- [Solução de problemas](#solução-de-problemas)
- [Limitações](#limitações)
- [Desenvolvimento](#desenvolvimento)

## Requisitos

| O quê | Por quê |
|---|---|
| **Linux com sessão X11** (Pop!_OS, Ubuntu com "Ubuntu on Xorg", Mint…) | Os atalhos globais e a tela virtual usam recursos do X11. Para ver qual é a sua sessão: `echo $XDG_SESSION_TYPE` (precisa mostrar `x11`). |
| `xrandr` | Cria a tela virtual de **Esconder do compartilhamento**. Já vem instalado nas distribuições comuns. |
| Bandeja do sistema (opcional) | Ícone para mostrar/esconder, rolar e sair. Sem ela, tudo funciona pelo menu do botão direito. |
| [uv](https://docs.astral.sh/uv/) | Só para rodar a partir do código ou compilar. O executável pronto não precisa dele. |

## Instalação

### Executável pronto

1. Em **Releases**, baixe `teleprompter-flutuante-linux`.
2. Dê permissão de execução e abra com o seu texto:

   ```bash
   chmod +x teleprompter-flutuante-linux
   ./teleprompter-flutuante-linux meu-texto.txt
   ```

Cada push na `main` também gera o executável em **Actions → Build → Artifacts**.

### A partir do código

```bash
git clone https://github.com/vieiraes/teleprompter-flutuante.git
cd teleprompter-flutuante
uv run python teleprompter_flutuante.py exemplos/exemplo.txt
```

Na primeira vez, o uv baixa o Python 3.12 e as dependências sozinho.

### No menu de aplicativos

```bash
./install.sh            # compila, copia para ~/.local/bin e cria o atalho no menu
./install.sh --remove   # desinstala (a configuração fica guardada)
```

Depois disso, procure **Teleprompter Flutuante** no menu ou rode `teleprompter-flutuante meu-texto.txt`.

## Primeiros passos

1. Abra o app com um texto, como mostrado acima, ou abra sem texto e use **botão direito → Abrir texto…**.
   Também dá para arrastar um `.txt` para cima da faixa.
2. Botão direito → **Encaixar no alto, abaixo da webcam**. A faixa vai para o alto da tela,
   centralizada.
3. Ajuste a largura e a altura pela alça no canto inferior direito. Faixas de 2 a 4 linhas e
   com metade da largura da tela fazem os olhos andarem menos.
4. Aperte `Ctrl+Alt+Espaço` para rolar e de novo para pausar. Use `Ctrl+Alt+↑ / ↓` até a
   velocidade acompanhar a sua fala.
5. Quando estiver tudo no lugar: botão direito → **Travar posição e tamanho**, para não
   arrastar a faixa sem querer.

## O arquivo de texto

```text
# Abertura

Bom dia! Hoje eu vou mostrar como funciona o nosso produto.

# Demonstração

Primeiro, a tela de cadastro.
Depois, o relatório do mês.
```

| No arquivo | Na faixa |
|---|---|
| Linha começando com `#` | **Título da parte**: pequeno, em amarelo e em maiúsculas. Serve de marcador, não é para ler. |
| Linha em branco | Espaço entre parágrafos. |
| Qualquer outra linha | Texto para ler, quebrado automaticamente na largura da faixa. |

- O arquivo pode estar em UTF-8 (com ou sem BOM) ou no padrão do Windows (cp1252).
  Acentos funcionam nos dois.
- **Edite à vontade com a faixa aberta.** Ao salvar o arquivo, o texto se atualiza sozinho
  e a leitura continua do mesmo ponto.
- `Ctrl+Alt+PgUp / PgDn` pulam de uma parte para a outra. Ao pular, a primeira frase da parte
  fica na linha de leitura.
- Quando o texto começa com um título, o início é a primeira frase, não o título.

Veja um texto completo em [`exemplos/exemplo.txt`](exemplos/exemplo.txt).

## Controles

### Atalhos globais (funcionam com qualquer janela em foco)

Você pode estar no navegador, no editor ou no Meet: estes atalhos sempre chegam ao teleprompter.

| Ação | Atalho |
|---|---|
| Rolar / pausar | `Ctrl+Alt+Espaço` |
| Mais rápido / mais devagar | `Ctrl+Alt+↑` / `Ctrl+Alt+↓` |
| Voltar / avançar um pouco (2 linhas) | `Ctrl+Alt+←` / `Ctrl+Alt+→` |
| Parte anterior / próxima parte | `Ctrl+Alt+PgUp` / `Ctrl+Alt+PgDn` |
| Voltar ao início | `Ctrl+Alt+Home` |
| Mostrar / esconder a faixa | `Ctrl+Alt+H` |

### Com o mouse em cima da faixa

| Ação | Como |
|---|---|
| Mover | arrastar com o botão esquerdo |
| Redimensionar | arrastar a alça no canto inferior direito |
| Rolar o texto na mão | roda do mouse |
| Tamanho da letra | `Ctrl` + roda |
| Transparência do fundo (até "sem fundo") | `Shift` + roda |
| Transparência do texto | `Alt` + roda |
| Rolar / pausar | duplo clique |
| Menu completo | botão direito |

### Com a faixa em foco (depois de clicar nela)

| Ação | Tecla |
|---|---|
| Rolar / pausar | `Espaço` (`Esc` só pausa) |
| Velocidade | `↑` / `↓` |
| Voltar / avançar | `←` / `→` |
| Parte anterior / próxima | `PgUp` / `PgDn` |
| Início | `Home` |
| Tamanho da letra | `+` / `-` |
| Transparência do fundo | `[` / `]` |
| Abrir texto | `Ctrl+O` |
| Sair | `Ctrl+Q` |

### O que a faixa mostra

- **Linha de leitura:** a faixa mais clara entre as duas setinhas amarelas. Leia sempre a
  linha que está nela. A altura dela se muda em **menu → Linha de leitura**.
- **Texto já lido:** fica esmaecido, acima da linha de leitura.
- **`❚❚` no canto:** o texto está pausado.
- **"oculto na live" no canto:** **Esconder do compartilhamento** está ligado.
- **Barrinha amarela embaixo:** quanto do texto já passou.
- Avisos rápidos ("Velocidade 9", "Texto 60%", "Texto atualizado") aparecem no canto por
  um segundo.

### Menu (botão direito)

Rolar/Pausar · Voltar ao início · Abrir texto… · Recarregar texto · Velocidade ·
Tamanho da letra · Aparência… · Fundo · Transparência do texto · Cor do texto ·
Alinhamento (centro ou esquerda) · Linha de leitura · Encaixar no alto ·
Travar posição e tamanho · Esconder do compartilhamento · Atalhos e ajuda · Sair.

O ícone na bandeja do sistema tem Mostrar/esconder, Rolar/Pausar, Abrir texto e Sair.
Um clique no ícone mostra ou esconde a faixa.

## Aparência

**Botão direito → Aparência…** abre controles deslizantes que mudam a faixa na hora:

| Controle | Faixa | Para quê |
|---|---|---|
| **Fundo** | 0% (sem fundo) a 100% | Fundo mais transparente deixa ver o que está atrás. |
| **Texto** | 15% a 100% | Letra menos brilhante cansa menos a vista. |
| **Letra** | 18 a 120 px | Tamanho da letra. |
| **Cor do texto** | Branco, Cinza claro, Cinza, Creme, Amarelo suave | Branco puro pode ofuscar; cinza claro e creme são mais confortáveis. |

**Padrão** volta tudo ao original: fundo 80%, texto 100%, branco, 40 px.
Para começar, uma combinação confortável é **fundo 60%, texto 70%, Cinza claro**.

## Esconder do compartilhamento

No Linux, nenhum programa consegue se esconder sozinho da captura de tela: se você
compartilha a **tela inteira**, tudo que está nela aparece para os outros. A solução é
compartilhar uma tela que não inclui a faixa.

### Como funciona

Com a opção ligada, o app cria (com `xrandr --setmonitor`) uma **tela virtual chamada
TELA-DA-LIVE**. Ela é a sua tela inteira **menos a faixa de cima**, onde está o teleprompter.
A sua área de trabalho não muda nada: a TELA-DA-LIVE só aparece na lista de telas que os
programas oferecem para compartilhar.

```text
┌──────────────────────────────────────────┐  ← barra do sistema
│      ┌──── faixa do teleprompter ────┐   │  ← fica de fora
├──────┴───────────────────────────────┴───┤
│                                          │
│              TELA-DA-LIVE                │  ← é isto que os outros veem
│     (navegador, slides, editor…)         │
│                                          │
└──────────────────────────────────────────┘
```

### Passo a passo no Google Meet

1. Botão direito na faixa → **Encaixar no alto, abaixo da webcam**.
2. Botão direito → **Esconder do compartilhamento (Meet/OBS)**. Uma janela explica os
   próximos passos, e a faixa fica **travada** no lugar enquanto a opção estiver ligada
   (mexer nela deixaria a TELA-DA-LIVE errada).
3. No Meet, clique em **Apresentar** → aba **Tela inteira**.
4. Vão aparecer duas telas. Escolha a que **não mostra a faixa** na miniatura (a mais baixa)
   → **Compartilhar**.
5. **Confira antes de começar:** o que aparece na miniatura é o que os outros veem.
   Se a faixa aparecer nela, é a tela errada.

Para desligar, desmarque a opção no menu. Ao sair do app, a TELA-DA-LIVE é removida; ao abrir
de novo, ela volta sozinha, porque a opção fica lembrada.

### No OBS

Na fonte **Captura de tela**, escolha a TELA-DA-LIVE, se ela aparecer na lista. Se não aparecer:

1. Use a tela normal na **Captura de tela**.
2. Clique com o botão direito na fonte → **Filtros**.
3. Em **Filtros de efeito**, clique em **+** → **Recortar/Preencher**.
4. Em **Topo**, coloque o número que aparece em **menu → Como compartilhar sem a faixa…**.
   Os outros lados ficam em 0.
5. Com a fonte selecionada, `Ctrl+F` (Ajustar à tela).

### Sem compartilhar a tela

Se você aparece só pela câmera, ninguém vê a faixa: ela existe apenas no seu monitor.
Nesse caso, a opção não é necessária.

## Dicas para ler com naturalidade

- **Faixa estreita e perto da webcam.** Quanto menos os olhos andam para os lados, menos
  dá para perceber a leitura. Metade da largura da tela é um bom começo.
- **Velocidade pela fala, não o contrário.** Comece devagar (velocidade 6 a 8 com letra 40)
  e ajuste com `Ctrl+Alt+↑ / ↓` no ensaio.
- **Pause nas perguntas.** `Ctrl+Alt+Espaço` pausa sem tirar o foco do Meet.
- **Escreva como fala.** Frases curtas, uma ideia por parágrafo, e títulos `#` para cada
  bloco, assim `Ctrl+Alt+PgDn` leva direto ao próximo assunto.
- **Notas que não são para ler** podem ficar no fim do arquivo, sob um título como
  `# Notas — não ler`.

## Configuração salva

A posição, o tamanho, o último arquivo e as preferências (velocidade, letra, aparência,
alinhamento, linha de leitura, trava e "esconder do compartilhamento") ficam em
`~/.config/teleprompter-flutuante/config.json`. Apagar esse arquivo volta tudo ao padrão.
Valores inválidos nele são corrigidos ao abrir.

## Solução de problemas

| Problema | O que fazer |
|---|---|
| Os atalhos `Ctrl+Alt+…` não funcionam | Outro programa já usa a combinação. O app avisa pela bandeja quais não conseguiu registrar. Confira também se a sessão é X11 (`echo $XDG_SESSION_TYPE`). |
| A TELA-DA-LIVE não aparece no Meet | Feche e abra de novo a janela de **Apresentar**: a lista de telas é lida na hora. Confira com `xrandr --listmonitors` se ela existe. No OBS, use o recorte do topo. |
| A faixa aparece na live | A tela compartilhada é a inteira, e não a TELA-DA-LIVE. Pare de apresentar e escolha a outra tela. |
| Ficou uma TELA-DA-LIVE sobrando (o app fechou de repente) | `xrandr --delmonitor TELA-DA-LIVE`, ou abra o app e desligue a opção. |
| A faixa sumiu | `Ctrl+Alt+H` ou clique no ícone da bandeja. Se ela tiver ido para fora da tela (monitor removido), o app a traz de volta ao abrir. |
| Acentos aparecem errados | Salve o `.txt` em UTF-8. |
| Não consigo mover a faixa | Ela está travada: menu → desmarque **Travar posição e tamanho**. Com **Esconder do compartilhamento** ligado, desligue essa opção antes. |

## Limitações

- **Só Linux com X11.** No Wayland não há atalhos globais nem tela virtual. No Windows e no
  macOS o próprio sistema permite esconder uma janela da captura, mas essas versões ainda não existem.
- A TELA-DA-LIVE cobre a largura inteira da tela, então quem assiste vê a sua tela um pouco
  mais baixa (sem a faixa de cima).
- O app lê texto puro. Formatação de Markdown (negrito, listas) aparece como texto, exceto
  os títulos `#`.

## Desenvolvimento

```bash
uv run --group dev pytest -q        # testes (rodam sem abrir janela)
uv run --group build build.py       # gera dist/teleprompter-flutuante
```

| Arquivo | Conteúdo |
|---|---|
| `teleprompter_flutuante.py` | O app inteiro: leitura do texto, desenho da faixa, rolagem, atalhos globais (python-xlib), tela virtual (xrandr), menus e Aparência. |
| `tests/` | Testes de leitura do texto, configuração e rolagem (Qt em modo `offscreen`). |
| `build.py` | Gera o executável único com PyInstaller. |
| `install.sh` | Instala o executável e o atalho no menu de aplicativos. |
| `.github/workflows/build.yml` | Roda os testes e gera o executável a cada push; numa tag `v*`, publica a Release. |
| `exemplos/exemplo.txt` | Texto de exemplo que explica o uso. |

Para publicar uma versão: atualize `version` no `pyproject.toml`, `APP_VERSION` no app e o
[CHANGELOG.md](CHANGELOG.md), e então `git tag vX.Y.Z && git push --tags`.

---

Desenvolvido por Bruno Vieira.
