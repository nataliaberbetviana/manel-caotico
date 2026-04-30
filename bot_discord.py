import discord
from discord.ext import commands
import pandas as pd
import random
import os
from dotenv import load_dotenv

# Configuração de Intents
intents = discord.Intents.default()
intents.message_content = True
intents.members = True
bot = commands.Bot(command_prefix="!", intents=intents)

class JogoCaos:
    def __init__(self):
        self.pretas = pd.read_csv('cartas_pretas.csv').iloc[:, 0].tolist()
        self.brancas = pd.read_csv('cartas_brancas.csv').iloc[:, 0].tolist()
        random.shuffle(self.brancas)
        self.jogadores = {}
        self.ultimo_vencedor = None
        self.juiz_atual = None
        self.carta_ativa = None
        self.respostas_rodada = {}
        self.palpites = {}
        self.score_vitoria = 5

jogo = JogoCaos()

# --- COMPONENTES DE INTERFACE ---

class SelectCarta(discord.ui.Select):
    def __init__(self, mao):
        options = [
            discord.SelectOption(label=f"Carta {i+1}", description=carta[:50], value=str(i))
            for i, carta in enumerate(mao)
        ]
        super().__init__(placeholder="Selecione a carta para jogar...", options=options)

    async def callback(self, interaction: discord.Interaction):
        uid = interaction.user.id
        if uid == jogo.juiz_atual:
            return await interaction.response.send_message("O Juiz não joga cartas brancas!", ephemeral=True)
        if uid in jogo.respostas_rodada:
            return await interaction.response.send_message("Você já enviou sua carta!", ephemeral=True)

        idx = int(self.values[0])
        carta_escolhida = jogo.jogadores[uid]['mao'].pop(idx)
        jogo.jogadores[uid]['mao'].append(jogo.brancas.pop())
        jogo.respostas_rodada[uid] = carta_escolhida

        await interaction.response.send_message(f"✅ Você jogou: **{carta_escolhida}**", ephemeral=True)
        await interaction.channel.send(f"🃏 **{interaction.user.name}** enviou uma carta!")

class MenuPalpite(discord.ui.Select):
    def __init__(self, opcoes_cartas):
        options = [
            discord.SelectOption(label=f"Frase: {txt[:80]}", value=str(uid))
            for uid, txt in opcoes_cartas
        ]
        super().__init__(placeholder="Qual frase o juiz vai escolher?", options=options)

    async def callback(self, interaction: discord.Interaction):
        uid = interaction.user.id
        if uid == jogo.juiz_atual:
            return await interaction.response.send_message("O juiz não aposta!", ephemeral=True)
        if uid in jogo.palpites:
            return await interaction.response.send_message("Você já apostou!", ephemeral=True)

        jogo.palpites[uid] = int(self.values[0])
        await interaction.response.send_message(f"🎯 Aposta registrada!", ephemeral=True)

class PainelPrivado(discord.ui.View):
    @discord.ui.button(label="Minha Mão 🃏", style=discord.ButtonStyle.blurple)
    async def ver_mao(self, interaction: discord.Interaction, button: discord.ui.Button):
        uid = interaction.user.id
        if uid not in jogo.jogadores:
            return await interaction.response.send_message("Use !entrar primeiro!", ephemeral=True)

        mao = jogo.jogadores[uid]['mao']
        if not mao:
            return await interaction.response.send_message("Aguarde a rodada começar para receber suas cartas!", ephemeral=True)

        msg = "**Sua Mão:**\n" + "\n".join([f"**{i+1}:** {c}" for i, c in enumerate(mao)])
        view = discord.ui.View()
        view.add_item(SelectCarta(mao))
        await interaction.response.send_message(msg, view=view, ephemeral=True)

# --- COMANDOS ---

@bot.command()
async def setscore(ctx, valor: int = None):
    if valor is None:
        return await ctx.send("❌ Erro: Você precisa digitar o valor. Ex: `!setscore 10`")
    jogo.score_vitoria = valor
    await ctx.send(f"⚙️ **Score configurado:** A partida agora termina com **{valor}** pontos!")

@bot.command()
async def entrar(ctx):
    uid = ctx.author.id
    if uid not in jogo.jogadores:
        # Agora não damos as cartas aqui
        jogo.jogadores[uid] = {"nome": ctx.author.name, "pontos": 0, "partidas": 0, "mao": []}
        await ctx.send(f"✅ {ctx.author.name} entrou! (Score alvo: **{jogo.score_vitoria}**)")
    else:
        await ctx.send("Você já está no jogo!")

@bot.command()
async def rodada(ctx):
    if len(jogo.jogadores) < 3:
        return await ctx.send("Precisa de pelo menos 3 jogadores!")

    jogo.respostas_rodada = {}
    jogo.palpites = {}

    uids = list(jogo.jogadores.keys())
    pesos = [1.2 if uid == jogo.ultimo_vencedor else 1.0 for uid in uids]
    jogo.juiz_atual = random.choices(uids, weights=pesos, k=1)[0]
    juiz_user = await bot.fetch_user(jogo.juiz_atual)

    opcoes = random.sample(jogo.pretas, 3)
    view_preta = discord.ui.View()

    for opt in opcoes:
        label_texto = (opt[:77] + '...') if len(opt) > 80 else opt
        async def callback(inter, texto=opt):
            if inter.user.id != jogo.juiz_atual:
                return await inter.response.send_message("Você não é o juiz!", ephemeral=True)

            jogo.carta_ativa = texto

            # DISTRIBUI AS CARTAS APENAS AGORA
            for p_id in jogo.jogadores:
                if not jogo.jogadores[p_id]['mao']:
                    jogo.jogadores[p_id]['mao'] = [jogo.brancas.pop() for _ in range(10)]

            await inter.response.send_message(f"✅ Tema definido!")
            await ctx.send(f"🎴 **TEMA ESCOLHIDO:**\n> **{texto}**\n\n*Clique em 'Minha Mão' (na mensagem do entrar) para jogar!*", view=PainelPrivado())

        btn = discord.ui.Button(label=label_texto, style=discord.ButtonStyle.secondary)
        btn.callback = callback
        view_preta.add_item(btn)

    await ctx.send(f"⚖️ **Juiz da rodada:** {juiz_user.name}\nEscolha o tema da rodada:", view=view_preta)

@bot.command()
async def apostar(ctx):
    if not jogo.respostas_rodada:
        return await ctx.send("Ninguém enviou cartas ainda!")

    opcoes_cartas = list(jogo.respostas_rodada.items())
    random.shuffle(opcoes_cartas)

    view = discord.ui.View()
    view.add_item(MenuPalpite(opcoes_cartas))

    # Adicionada a pergunta/tema ao apostar
    await ctx.send(f"🕵️ **TEMA:** {jogo.carta_ativa}\nEm qual frase você aposta?", view=view)

@bot.command()
async def revelar(ctx):
    if ctx.author.id != jogo.juiz_atual:
        return await ctx.send("Apenas o Juiz pode revelar!")

    if len(jogo.respostas_rodada) < (len(jogo.jogadores) - 1):
        return await ctx.send("Aguarde todos os jogadores enviarem suas cartas!")

    await ctx.send(f"📋 **JULGAMENTO PARA O TEMA:**\n> **{jogo.carta_ativa}**")

    view_vitoria = discord.ui.View()
    respostas_lista = list(jogo.respostas_rodada.items())
    random.shuffle(respostas_lista)

    for i, (uid, carta) in enumerate(respostas_lista):
        async def vitoria_callback(inter, v_uid=uid, v_carta=carta):
            if inter.user.id != jogo.juiz_atual:
                return await inter.response.send_message("Você não é o juiz!", ephemeral=True)

            num_vagas = max(1, jogo.carta_ativa.count("___"))
            jogo.jogadores[v_uid]['pontos'] += num_vagas
            jogo.ultimo_vencedor = v_uid

            res_final = f"🏆 **{jogo.jogadores[v_uid]['nome']}** venceu a rodada (+{num_vagas} pts)!\n"

            for apostador, alvo in jogo.palpites.items():
                if alvo == v_uid:
                    jogo.jogadores[apostador]['pontos'] += 1
                    res_final += f"🎯 **{jogo.jogadores[apostador]['nome']}** acertou o palpite (+1 pt)!\n"

            await inter.response.send_message(res_final)

            if jogo.jogadores[v_uid]['pontos'] >= jogo.score_vitoria:
                jogo.jogadores[v_uid]['partidas'] += 1
                await ctx.send(f"👑 **{jogo.jogadores[v_uid]['nome'].upper()} GANHOU A PARTIDA!**")
                for p_id in jogo.jogadores: jogo.jogadores[p_id]['pontos'] = 0
            else:
                await ctx.send(f"Próxima rodada! (Alvo: **{jogo.score_vitoria}**)")

        btn = discord.ui.Button(label=f"Frase {i+1}", style=discord.ButtonStyle.success)
        btn.callback = vitoria_callback
        view_vitoria.add_item(btn)
        await ctx.send(f"**{i+1}:** {carta}")

    await ctx.send("⚖️ Juiz, escolha o número da frase vencedora:", view=view_vitoria)

@bot.command()
async def placar(ctx):
    embed = discord.Embed(title="📊 Placar do Manel Caótico", color=discord.Color.gold())
    for uid, d in jogo.jogadores.items():
        embed.add_field(
            name=d['nome'],
            value=f"✨ Pontos: **{d['pontos']}/{jogo.score_vitoria}**\n🏆 Vitórias: **{d['partidas']}**",
            inline=False
        )
    await ctx.send(embed=embed)



load_dotenv()
TOKEN = os.getenv('DISCORD_TOKEN')
bot.run(TOKEN)