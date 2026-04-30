# 🃏 Manel Caótico

[![Discord.py](https://img.shields.io/badge/discord.py-2.7.1-blue.svg)](https://discordpy.readthedocs.io/en/stable/)
[![Python 3.14+](https://img.shields.io/badge/python-3.14+-yellow.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](https://opensource.org/licenses/MIT)

Um bot interativo para Discord inspirado no jogo clássico de cartas contra a humanidade. O jogo desafia os jogadores a criarem as combinações mais absurdas, engraçadas ou caóticas a partir de temas sugeridos.

## 🚀 Funcionalidades

O projeto oferece duas formas de jogo:
* **Versão Discord**: Interface moderna com botões e menus de seleção (Dropdowns) para uma experiência fluida no servidor.
* **Versão Terminal**: Versão clássica em texto para partidas rápidas localmente[cite: 3].

### Mecânicas de Jogo
* **Seleção de Juiz**: Sorteio automatizado do juiz com pesos baseados no histórico de vitórias[cite: 3].
* **Sistema de Palpites**: Jogadores podem apostar em quem será o vencedor da rodada para ganhar pontos extras[cite: 3].
* **Gestão de Cartas**: Distribuição automática de 10 cartas exclusivas por jogador e reposição imediata após o uso[cite: 3].
* **Placar Dinâmico**: Acompanhamento de pontos da partida atual e total de partidas vencidas.

## 🛠️ Instalação e Configuração

### Pré-requisitos
Certifique-se de ter o Python 3.14 ou superior instalado. As dependências necessárias estão listadas no arquivo `requirements.txt`[cite: 5].

### Passo a Passo

1. **Clone o repositório**:
   ```bash
   git clone [https://github.com/nataliaberbetviana/manel-caotico.git](https://github.com/nataliaberbetviana/manel-caotico.git)
   cd manel-caotico
   ```

2. **Instale as dependências**:
    ```bash
   pip install -r requirements.txt
    ```

3. **Configure as variáveis de ambiente**
Crie um arquivo `.env` na raiz do projeto e adicione seu token do Discord:
    ```
   DISCORD_TOKEN=seu_token_aqui
   ```
4. **Prepare as Cartas**:
Certifique-se de que os arquivos `cartas_pretas.csv` e `cartas_brancas.csv` estão na raiz do projeto.

### 🎮 Como Jogar (Discord)
1. Inicie o bot com `python bot_discord.py`.
2. Use o comando `!entrar` para ingressar na partida.
3. Defina a pontuação para vitória com `!setscore <valor>`. 
4. Inicie uma rodada com `!rodada`.
5. **O Juiz**: Escolhe o tema da rodada entre opções sugeridas. 
6. **Os Jogadores**: Selecionam a melhor carta branca para o tema. 
7. **Palpites**: Use `!apostar` para tentar adivinhar a escolha do juiz. 
8. **Revelação**: O juiz usa `!revelar` para escolher o vencedor.

### 📝 Comandos Disponíveis
| Comando | Descrição                                        | 
| :--- |:-------------------------------------------------|
| !entrar | Registra o usuário no jogo atual.                | 
| !setscore | Define o limite de pontos para ganhar a partida. |
| !rodada | Inicia um novo sorteio de juiz e tema.           |
| !apostar | Abre o menu de palpites para os jogadores.       | 
| !revelar | Permite ao juiz escolher a frase vencedora.      |
| !placar | Exibe o ranking atual dos jogadores.             |

### ⚖️ Licença
Este projeto está licenciado sob a Licença MIT - consulte o arquivo LICENSE para detalhes.