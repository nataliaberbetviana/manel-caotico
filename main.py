import pandas as pd
import random
import os
import time

def limpar_tela():
    # Limpa o terminal (cls para windows, clear para linux)
    os.system('cls' if os.name == 'nt' else 'clear')

class JogoTerminal:
    def __init__(self):
        # Carregamento dos dados[cite: 3]
        self.pretas = pd.read_csv('cartas_pretas.csv').iloc[:, 0].tolist()
        self.brancas = pd.read_csv('cartas_brancas.csv').iloc[:, 0].tolist()
        random.shuffle(self.brancas)

        self.jogadores = {} # {nome: {'pontos': 0, 'partidas': 0, 'mao': []}}
        self.ultimo_vencedor = None
        self.score_vitoria = 5

    def adicionar_jogador(self, nome):
        # Cada um começa com 10 cartas exclusivas[cite: 6]
        mao = [self.brancas.pop() for _ in range(10)]
        self.jogadores[nome] = {'pontos': 0, 'partidas': 0, 'mao': mao}

    def placar(self):
        print("\n" + "="*40)
        print(f"{'JOGADOR':<15} | {'PONTOS':<8} | {'PARTIDAS'}")
        print("-" * 40)
        for nome, dados in self.jogadores.items():
            print(f"{nome:<15} | {dados['pontos']:<8} | {dados['partidas']}")
        print("="*40 + "\n")

    def rodada(self):
        participantes = list(self.jogadores.keys())

        # Sorteio do Juiz (20% mais chance para o último vencedor)[cite: 3, 6]
        pesos = [1.2 if p == self.ultimo_vencedor else 1.0 for p in participantes]
        juiz = random.choices(participantes, weights=pesos, k=1)[0]
        ativos = [p for p in participantes if p != juiz]

        limpar_tela()
        print(f"--- RODADA INICIADA ---")
        print(f"JUIZ DA VEZ: {juiz}")

        # Juiz escolhe a carta preta entre 3 opções[cite: 3, 6]
        opcoes_p = [self.pretas.pop() for _ in range(3)]
        print(f"\n{juiz}, escolha o tema da rodada:")
        for i, c in enumerate(opcoes_p): print(f"[{i}] {c}")

        idx_p = int(input("Escolha (0, 1 ou 2): "))
        carta_p = opcoes_p[idx_p]
        num_vagas = max(1, carta_p.count("___"))

        # FASE DE ESCOLHA (Privada)
        respostas = {}
        for p in ativos:
            limpar_tela()
            print(f"Vez de {p}. (Os outros devem desviar o olhar!)")
            print(f"\nCARTA PRETA: {carta_p}")
            print("\nSUA MÃO:")
            for i, c in enumerate(self.jogadores[p]['mao']):
                print(f"[{i}] {c}")

            escolhas_p = []
            for n in range(num_vagas):
                idx = int(input(f"Escolha a carta {n+1}: "))
                escolhas_p.append(self.jogadores[p]['mao'].pop(idx))
                # Repõe a carta imediatamente[cite: 6]
                self.jogadores[p]['mao'].append(self.brancas.pop())

            respostas[p] = escolhas_p
            input("\nPronto! Aperte ENTER e chame o próximo...")

        # FASE DE PALPITE
        limpar_tela()
        print("--- HORA DO PALPITE ---")
        print("Tentem adivinhar quem o juiz vai escolher!")
        palpites = {}
        for p in ativos:
            print(f"\n{p}, quem você acha que ganha?")
            for i, cand in enumerate(ativos):
                print(f"[{i}] {cand}: {' | '.join(respostas[cand])}")
            idx_pal = int(input("Seu palpite (índice): "))
            palpites[p] = ativos[idx_pal]

        # FASE DO JUIZ
        limpar_tela()
        print(f"--- {juiz}, SUA DECISÃO FINAL ---")
        print(f"CARTA PRETA: {carta_p}")
        for i, cand in enumerate(ativos):
            print(f"[{i}] {' | '.join(respostas[cand])}")

        venc_idx = int(input("\nQual a melhor resposta? "))
        vencedor = ativos[venc_idx]
        self.ultimo_vencedor = vencedor

        # PONTUAÇÃO[cite: 6]
        self.jogadores[vencedor]['pontos'] += num_vagas
        print(f"\nO vencedor foi {vencedor}!")

        for p, pal in palpites.items():
            if pal == vencedor:
                self.jogadores[p]['pontos'] += 1
                print(f"{p} acertou o palpite e ganhou +1!")

        self.placar()
        time.sleep(3)

# --- EXECUÇÃO DO JOGO ---
jogo = JogoTerminal()

print("--- BEM-VINDA AO MANEL CAÓTICO (VERSÃO TERMINAL) ---")
jogo.score_vitoria = int(input("Score para ganhar a partida (min 5): "))

while True:
    nome = input(f"Nome do jogador {len(jogo.jogadores)+1} (ou ENTER para iniciar): ").strip()
    if nome == "" and len(jogo.jogadores) >= 3: break
    if nome != "": jogo.adicionar_jogador(nome)

while True:
    jogo.rodada()

    # Verifica fim da partida
    vencedor_partida = None
    for p, dados in jogo.jogadores.items():
        if dados['pontos'] >= jogo.score_vitoria:
            vencedor_partida = p
            break

    if vencedor_partida:
        print(f"\n🏆 {vencedor_partida.upper()} GANHOU A PARTIDA! 🏆")
        jogo.jogadores[vencedor_partida]['partidas'] += 1
        cont = input("Jogar outra partida? (s/n): ").lower()
        if cont == 's':
            for p in jogo.jogadores: jogo.jogadores[p]['pontos'] = 0
            continue
        else: break