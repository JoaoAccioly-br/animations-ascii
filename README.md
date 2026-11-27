# Animations ASCII

Coleção de animações 3D em ASCII TrueColor — **zero dependências** em Python (Linux, macOS e Windows PowerShell/CMD) e versões interativas em HTML para navegador/GitHub Pages.

## Estrutura

```text
animations_ascii/
└── tulip_bouquet/
    ├── tulip_bouquet.py   # Versão terminal (Python 3, zero dependências)
    └── index.html         # Versão navegador (60 FPS, teclado + toque/mouse)
```

---

## 🌷 Tulip Bouquet (`tulip_bouquet/`)

Um buquê 3D de 12 tulipas com 16 estágios de desabrochar, papel translúcido, laço de cetim se amarrando, rajadas de brisa, órbita 3D, borboleta pousando nas flores, vagalumes e estrelas cadentes.

### Rodar no terminal

**Linux / macOS:**
```bash
python3 tulip_bouquet/tulip_bouquet.py
python3 tulip_bouquet/tulip_bouquet.py --fps 60 --theme lavender --hearts
python3 tulip_bouquet/tulip_bouquet.py --msg "P A R A   V O C E|C O M   C A R I N H O" --hearts --no-hud
```

**Windows (PowerShell / CMD):**
```powershell
python tulip_bouquet\tulip_bouquet.py
python tulip_bouquet\tulip_bouquet.py --fps 60 --theme sunset --hearts
```

#### Opções CLI
* `--msg "TEXTO"` — legenda personalizada (use `|` para alternar várias frases)
* `--theme {pink,red,lavender,yellow,sunset,ivory}` — tema de cor inicial
* `--hearts` — ativa corações `<3` flutuando em 3D e `<3` pulsando na legenda
* `--no-hud` — inicia no modo limpo sem HUD
* `--fps N` — FPS alvo (padrão `30`)
* `--snapshot T` — renderiza um único frame no segundo `T` e sai

### Rodar no navegador / GitHub Pages

Abra `tulip_bouquet/index.html` diretamente no navegador (ou publique o repositório no GitHub Pages e acesse `/tulip_bouquet/`).

Parâmetros aceitos na URL (use `-` entre palavras e `|` entre frases; o espaçamento estético é aplicado automaticamente):
```text
tulip_bouquet/?theme=lavender&hearts=1
tulip_bouquet/?msg=PARA-VOCE|COM-CARINHO&hearts=1&nohud=1
```

### Controles interativos (terminal e navegador)

| Tecla / Ação | Efeito |
| --- | --- |
| `Espaço` *(ou clique/toque no HTML)* | Dispara rajada de vento + chuva de pétalas |
| `c` | Troca o tema de cor com transição suave |
| `v` *(no HTML)* | Liga/desliga corações `<3` ao vivo |
| `←` / `→` ou `a` / `d` *(ou arrastar no HTML)* | Gira o buquê em 3D |
| `o` / `0` | Centraliza a câmera / pausa ou retoma a órbita |
| `h` | Oculta ou exibe o HUD (modo presente) |
| `r` | Reinicia a animação do zero |
| `q` / `Esc` *(no terminal)* | Sai |
