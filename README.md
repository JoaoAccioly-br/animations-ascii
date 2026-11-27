# Animations ASCII

Coleção de animações 3D em ASCII TrueColor — **zero dependências** em Python (Linux, macOS e Windows PowerShell/CMD) e versões interativas em HTML para navegador/GitHub Pages.

## Estrutura

```text
animations_ascii/
├── tulip_bouquet/
│   ├── tulip_bouquet.py              # Versão terminal (Python 3, zero dependências)
│   └── index.html                    # Versão navegador (60 FPS, teclado + toque/mouse)
├── sakura_moonlight/
│   ├── sakura_moonlight.py           # Versão terminal (Python 3, zero dependências)
│   └── index.html                    # Versão navegador (60 FPS, teclado + toque/mouse)
├── bioluminescent_jellyfish/
│   ├── bioluminescent_jellyfish.py   # Versão terminal (Python 3, zero dependências)
│   └── index.html                    # Versão navegador (60 FPS, teclado + toque/mouse)
└── saturn_cosmos/
    ├── saturn_cosmos.py              # Versão terminal (Python 3, zero dependências)
    └── index.html                    # Versão navegador (60 FPS, teclado + toque/mouse)
```

---

## 🌷 Tulip Bouquet (`tulip_bouquet/`)

Um buquê 3D de 12 tulipas com 16 estágios de desabrochar, papel translúcido, laço de cetim se amarrando, rajadas de brisa, órbita 3D, borboleta pousando nas flores, corações `<3` flutuantes, vagalumes e estrelas cadentes.

### Rodar no terminal

**Linux / macOS:**
```bash
python3 tulip_bouquet/tulip_bouquet.py
python3 tulip_bouquet/tulip_bouquet.py --fps 60 --theme lavender
python3 tulip_bouquet/tulip_bouquet.py --msg "P A R A   V O C E|C O M   C A R I N H O" --no-hud
```

**Windows (PowerShell / CMD):**
```powershell
python tulip_bouquet\tulip_bouquet.py
python tulip_bouquet\tulip_bouquet.py --fps 60 --theme sunset
```

#### Opções CLI
* `--msg "TEXTO"` — legenda personalizada (use `|` para alternar várias frases)
* `--theme {pink,red,lavender,yellow,sunset,ivory}` — tema de cor inicial
* `--hearts` / `--no-hearts` — ativa ou desativa corações `<3` flutuando em 3D e na legenda *(ativado por padrão)*
* `--no-hud` — inicia no modo limpo sem HUD
* `--fps N` — FPS alvo (padrão `60`)
* `--snapshot T` — renderiza um único frame no segundo `T` e sai

### Rodar no navegador / GitHub Pages

Abra `tulip_bouquet/index.html` diretamente no navegador (ou publique o repositório no GitHub Pages e acesse `/tulip_bouquet/`).

Parâmetros aceitos na URL (use `-` entre palavras e `|` entre frases; o espaçamento estético é aplicado automaticamente):
```text
tulip_bouquet/?theme=lavender
tulip_bouquet/?msg=PARA-VOCE|COM-CARINHO&nohud=1
tulip_bouquet/?hearts=0
```

### Controles interativos (terminal e navegador)

| Tecla / Ação | Efeito |
| --- | --- |
| `Espaço` *(ou clique/toque no HTML)* | Dispara rajada de vento + chuva de pétalas |
| `c` | Troca o tema de cor com transição suave |
| `v` | Liga/desliga corações `<3` ao vivo |
| `←` / `→` ou `a` / `d` *(ou arrastar no HTML)* | Gira o buquê em 3D |
| `o` / `0` | Centraliza a câmera / pausa ou retoma a órbita |
| `h` | Oculta ou exibe o HUD (modo presente) |
| `r` | Reinicia a animação do zero |
| `q` / `Esc` *(no terminal)* | Sai |

---

## 🌸 Sakura Moonlight (`sakura_moonlight/`)

Uma cerejeira japonesa arqueada em 3D crescendo sobre um lago noturno sob a lua cheia, com flores de 5 pétalas desabrochando em cascata, reflexo ondulado em tempo real na água, chuva de pétalas (*hanafubuki*) com ondulações ao tocar o lago, vagalumes, estrelas cadentes e lanternas flutuantes opcionais.

### Rodar no terminal

**Linux / macOS:**
```bash
python3 sakura_moonlight/sakura_moonlight.py
python3 sakura_moonlight/sakura_moonlight.py --theme midnight --lanterns
python3 sakura_moonlight/sakura_moonlight.py --msg "S A K U R A   M O O N|S O B   O   L U A R" --no-hud
```

**Windows (PowerShell / CMD):**
```powershell
python sakura_moonlight\sakura_moonlight.py
python sakura_moonlight\sakura_moonlight.py --theme autumn --lanterns
```

#### Opções CLI
* `--msg "TEXTO"` — legenda personalizada (use `|` para alternar várias frases)
* `--theme {sakura,midnight,autumn,sunset,winter}` — tema atmosférico inicial *(altera flores, lua, casca, água e partículas)*
* `--lanterns` — ativa lanternas de papel flutuantes refletidas no lago
* `--no-hud` — inicia no modo limpo sem HUD
* `--fps N` — FPS alvo (padrão `60`)
* `--snapshot T` — renderiza um único frame no segundo `T` e sai

### Rodar no navegador / GitHub Pages

Abra `sakura_moonlight/index.html` diretamente no navegador (ou acesse `/sakura_moonlight/` no GitHub Pages).

Parâmetros aceitos na URL:
```text
sakura_moonlight/?theme=midnight&lanterns=1
sakura_moonlight/?msg=SOB-O-LUAR|SAKURA&theme=sunset&nohud=1
```

### Controles interativos (terminal e navegador)

| Tecla / Ação | Efeito |
| --- | --- |
| `Espaço` *(ou clique/toque no HTML)* | Dispara rajada de vento *hanafubuki* + tempestade de pétalas |
| `c` | Troca o tema atmosférico com transição suave (`sakura`, `midnight`, `autumn`, `sunset`, `winter`) |
| `l` | Liga/desliga lanternas flutuantes ao vivo |
| `←` / `→` ou `a` / `d` *(ou arrastar no HTML)* | Gira a cena em 3D |
| `o` / `0` | Centraliza a câmera / pausa ou retoma a órbita |
| `h` | Oculta ou exibe o HUD (modo limpo) |
| `r` | Reinicia a animação do zero |
| `q` / `Esc` *(no terminal)* | Sai |

---

## 🪼 Bioluminescent Jellyfish (`bioluminescent_jellyfish/`)

Uma água-viva 3D translúcida com efeito Fresnel, núcleo interno brilhante em trevo de 4 folhas, 8 nervuras bioluminescentes pulsando em onda do topo do sino até as pontas dos 4 braços orais e 16 tentáculos ondulantes em 3D, rodeada por cardumes de peixes abissais, uma arraia-manta deslizando ao fundo, algas marinhas balançando, plâncton em espiral, bolhas subindo e feixes de luz subaquáticos.

### Rodar no terminal

**Linux / macOS:**
```bash
python3 bioluminescent_jellyfish/bioluminescent_jellyfish.py
python3 bioluminescent_jellyfish/bioluminescent_jellyfish.py --theme violet
python3 bioluminescent_jellyfish/bioluminescent_jellyfish.py --msg "D E E P   A B Y S S|L I V I N G   L I G H T" --no-hud
```

**Windows (PowerShell / CMD):**
```powershell
python bioluminescent_jellyfish\bioluminescent_jellyfish.py
python bioluminescent_jellyfish\bioluminescent_jellyfish.py --theme coral
```

#### Opções CLI
* `--msg "TEXTO"` — legenda personalizada (use `|` para alternar várias frases)
* `--theme {abyss,violet,emerald,coral,ghost}` — tema bioluminescente inicial
* `--no-rays` — desativa os feixes sutis de luz vindos da superfície
* `--no-hud` — inicia no modo limpo sem HUD
* `--fps N` — FPS alvo (padrão `60`)
* `--snapshot T` — renderiza um único frame no segundo `T` e sai

### Rodar no navegador / GitHub Pages

Abra `bioluminescent_jellyfish/index.html` diretamente no navegador (ou acesse `/bioluminescent_jellyfish/` no GitHub Pages).

Parâmetros aceitos na URL:
```text
bioluminescent_jellyfish/?theme=violet
bioluminescent_jellyfish/?msg=DEEP-ABYSS|LIVING-LIGHT&theme=emerald&nohud=1
```

### Controles interativos (terminal e navegador)

| Tecla / Ação | Efeito |
| --- | --- |
| `Espaço` *(ou clique/toque no HTML)* | Dispara pulso intenso de bioluminescência + impulso de nado + nuvem de faíscas 3D |
| `c` | Troca o tema de cor com transição suave (`abyss`, `violet`, `emerald`, `coral`, `ghost`) |
| `←` / `→` ou `a` / `d` *(ou arrastar no HTML)* | Gira a água-viva em 3D (360° contínuo) |
| `o` / `0` | Centraliza a câmera / pausa ou retoma a órbita |
| `h` | Oculta ou exibe o HUD (modo limpo) |
| `r` | Reinicia a animação do zero |
| `q` / `Esc` *(no terminal)* | Sai |

---

## 🪐 Saturn Cosmos (`saturn_cosmos/`)

Saturno esculpido em 3D real com achatamento polar, faixas atmosféricas em rotação e anéis concêntricos inclinados (anéis C, B, **Divisão de Cassini** e anel A) renderizados com z-buffer analítico — com a parte frontal cruzando na frente do planeta, a parte traseira passando por trás, sombras reais projetadas entre planeta e anéis, 3 luas orbitando com eclipses (Titã, Encélado com rastro gelado e Reia), poeira cintilante em rotação kepleriana, faixa diagonal da Via Láctea, estrelas com paralaxe 3D e chuvas de meteoros.

### Rodar no terminal

**Linux / macOS:**
```bash
python3 saturn_cosmos/saturn_cosmos.py
python3 saturn_cosmos/saturn_cosmos.py --theme eclipse
python3 saturn_cosmos/saturn_cosmos.py --msg "S A T U R N   C O S M O S|A D R I F T   I N   S T A R S" --no-hud
```

**Windows (PowerShell / CMD):**
```powershell
python saturn_cosmos\saturn_cosmos.py
python saturn_cosmos\saturn_cosmos.py --theme ice
```

#### Opções CLI
* `--msg "TEXTO"` — legenda personalizada (use `|` para alternar várias frases)
* `--theme {gold,ice,nebula,crimson,eclipse}` — tema cósmico inicial *(inclui o modo `eclipse` com silhueta escura e coroa luminosa esmeralda/prata)*
* `--no-hud` — inicia no modo limpo sem HUD
* `--fps N` — FPS alvo (padrão `60`)
* `--snapshot T` — renderiza um único frame no segundo `T` e sai

### Rodar no navegador / GitHub Pages

Abra `saturn_cosmos/index.html` diretamente no navegador (ou acesse `/saturn_cosmos/` no GitHub Pages).

Parâmetros aceitos na URL:
```text
saturn_cosmos/?theme=eclipse
saturn_cosmos/?msg=SATURN-COSMOS|ADRIFT-IN-STARS&theme=nebula&nohud=1
```

### Controles interativos (terminal e navegador)

| Tecla / Ação | Efeito |
| --- | --- |
| `Espaço` *(ou clique/toque no HTML)* | Dispara chuva de meteoros + onda luminosa cintilante percorrendo os anéis |
| `c` | Troca o tema cósmico com transição suave (`gold`, `ice`, `nebula`, `crimson`, `eclipse`) |
| `←` / `→` ou `a` / `d` *(ou arrastar no HTML)* | Gira a câmera ao redor de Saturno em 3D (360° contínuo) |
| `o` / `0` | Centraliza a câmera / pausa ou retoma a órbita |
| `h` | Oculta ou exibe o HUD (modo limpo) |
| `r` | Reinicia a animação do zero |
| `q` / `Esc` *(no terminal)* | Sai |
