import discord
from discord.ext import commands
import pandas as pd
import random
import os
from dotenv import load_dotenv

# ---------------------------------------------------------------------------
# CONFIGURAÇÃO
# ---------------------------------------------------------------------------

intents = discord.Intents.default()
intents.message_content = True
intents.members = True
bot = commands.Bot(command_prefix="!", intents=intents)

# ---------------------------------------------------------------------------
# ESTADO DO JOGO
# ---------------------------------------------------------------------------

class JogoCaos:
    def __init__(self):
        df_pretas = pd.read_csv('cartas_pretas.csv').iloc[:, 0].tolist()
        self.pretas = [c for c in df_pretas if not (str(c).startswith('(2)') or str(c).startswith('(3)'))]
        self.brancas = pd.read_csv('cartas_brancas.csv').iloc[:, 0].tolist()
        random.shuffle(self.brancas)

        self.jogadores        = {}   # uid -> {nome, pontos, partidas, mao}
        self.juiz_atual       = None
        self.ultimo_juiz      = None
        self.ultimo_vencedor  = None
        self.carta_ativa      = None
        self.respostas_rodada = {}   # uid -> texto da carta jogada
        self.palpites         = {}   # uid apostador -> uid alvo
        self.ordem_apostas    = []   # [(uid, texto)] embaralhado, igual para todos
        self.score_vitoria    = 5
        self.canal_origem     = None # ctx guardado do !rodada

    def repor_brancas(self):
        if len(self.brancas) < 15:
            extras = pd.read_csv('cartas_brancas.csv').iloc[:, 0].tolist()
            random.shuffle(extras)
            self.brancas.extend(extras)

jogo = JogoCaos()

# ---------------------------------------------------------------------------
# HELPERS
# ---------------------------------------------------------------------------

def label(texto: str, max_len: int = 80) -> str:
    return (texto[:max_len - 3] + '...') if len(texto) > max_len else texto

async def _enviar_placar(canal: discord.TextChannel):
    embed = discord.Embed(title="📊 Placar", color=discord.Color.gold())
    for dados in jogo.jogadores.values():
        embed.add_field(
            name=dados['nome'],
            value=f"✨ {dados['pontos']}/{jogo.score_vitoria} pts  |  🏆 {dados['partidas']} vitória(s)",
            inline=False
        )
    await canal.send(embed=embed)

async def verificar_vitoria():
    """Verifica se alguém bateu a meta. Retorna True se o jogo acabou."""
    for uid, dados in jogo.jogadores.items():
        if dados['pontos'] >= jogo.score_vitoria:
            dados['partidas'] += 1
            embed = discord.Embed(
                title="🎉 FIM DE JOGO!",
                description=f"**{dados['nome']}** venceu com **{dados['pontos']} pontos!**",
                color=discord.Color.gold()
            )
            await jogo.canal_origem.channel.send(embed=embed)
            for d in jogo.jogadores.values():
                d['pontos'] = 0
                d['mao'] = []
            return True
    return False

# ---------------------------------------------------------------------------
# FASE 1 — ESCOLHA DO TEMA
# Botão público → ephemeral com os 3 temas só para o Juiz
# ---------------------------------------------------------------------------

class ViewEscolherTema(discord.ui.View):
    """
    Fica visível no canal para todos, mas só o Juiz consegue abrir os temas.
    Quando o Juiz clica, recebe uma mensagem ephemeral com os 3 botões de tema.
    """
    def __init__(self, opcoes_pretas: list[str]):
        super().__init__(timeout=None)
        self.opcoes = opcoes_pretas

    @discord.ui.button(label="⚖️ Escolher Tema  (só o Juiz)", style=discord.ButtonStyle.danger)
    async def escolher_tema(self, inter: discord.Interaction, button: discord.ui.Button):
        if inter.user.id != jogo.juiz_atual:
            return await inter.response.send_message(
                "❌ Apenas o Juiz pode escolher o tema!", ephemeral=True
            )
        # Envia ephemeral com os temas — invisível para todos os outros
        await inter.response.send_message(
            "🎴 **Escolha o tema da rodada** *(só você está vendo):*",
            view=ViewTemasSoJuiz(self.opcoes, self),
            ephemeral=True
        )


class ViewTemasSoJuiz(discord.ui.View):
    """View ephemeral enviada ao Juiz com um botão por tema."""

    def __init__(self, opcoes: list[str], view_pai: ViewEscolherTema):
        super().__init__(timeout=120)
        self.view_pai = view_pai
        for opt in opcoes:
            btn = discord.ui.Button(label=label(opt), style=discord.ButtonStyle.primary)
            async def _cb(inter: discord.Interaction, texto=opt):
                await self._confirmar_tema(inter, texto)
            btn.callback = _cb
            self.add_item(btn)

    async def _confirmar_tema(self, inter: discord.Interaction, texto: str):
        jogo.carta_ativa = texto

        # Garante mão cheia para todos
        jogo.repor_brancas()
        for dados in jogo.jogadores.values():
            while len(dados['mao']) < 10:
                dados['mao'].append(jogo.brancas.pop())

        # Desabilita botões do ephemeral do Juiz
        for item in self.children:
            item.disabled = True
        await inter.response.edit_message(
            content=f"✅ Tema escolhido: **{texto}**\nAguarde os jogadores responderem.",
            view=self
        )

        # Anuncia o tema no canal público e abre painel de jogo
        await jogo.canal_origem.channel.send(
            f"🎴 **TEMA DA RODADA:**\n> **{texto}**\n\n"
            f"Jogadores, clique no botão abaixo para enviar sua resposta:",
            view=ViewJogarCarta()
        )

# ---------------------------------------------------------------------------
# FASE 2 — JOGAR CARTA
# Botão público → ephemeral com a mão só para aquele jogador
# ---------------------------------------------------------------------------

class ViewJogarCarta(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="🃏 Jogar Carta", style=discord.ButtonStyle.blurple)
    async def jogar_carta(self, inter: discord.Interaction, button: discord.ui.Button):
        uid = inter.user.id

        if uid not in jogo.jogadores:
            return await inter.response.send_message("Use `!entrar` primeiro!", ephemeral=True)
        if uid == jogo.juiz_atual:
            return await inter.response.send_message("Você é o Juiz — não joga carta nesta rodada!", ephemeral=True)
        if uid in jogo.respostas_rodada:
            return await inter.response.send_message("✅ Você já enviou sua carta!", ephemeral=True)

        mao = jogo.jogadores[uid]['mao']
        if not mao:
            return await inter.response.send_message("Sua mão está vazia!", ephemeral=True)

        view_mao = discord.ui.View(timeout=90)
        view_mao.add_item(SelectCartaEphemeral(uid, list(mao)))

        # Ephemeral: apenas este jogador vê sua mão
        await inter.response.send_message(
            f"🎴 **Tema:** _{jogo.carta_ativa}_\n\nEscolha sua carta *(só você está vendo):*",
            view=view_mao,
            ephemeral=True
        )


class SelectCartaEphemeral(discord.ui.Select):
    def __init__(self, uid: int, mao: list[str]):
        self._uid = uid
        options = [
            discord.SelectOption(label=f"Carta {i+1}", description=carta[:100], value=str(i))
            for i, carta in enumerate(mao)
        ]
        super().__init__(placeholder="Selecione sua carta...", min_values=1, max_values=1, options=options)

    async def callback(self, inter: discord.Interaction):
        uid = self._uid

        if uid in jogo.respostas_rodada:
            return await inter.response.edit_message(content="Você já enviou sua carta!", view=None)

        idx = int(self.values[0])
        carta_escolhida = jogo.jogadores[uid]['mao'].pop(idx)

        # Repõe a carta retirada
        jogo.repor_brancas()
        jogo.jogadores[uid]['mao'].append(jogo.brancas.pop())
        jogo.respostas_rodada[uid] = carta_escolhida

        # Confirma no ephemeral (só o jogador vê)
        self.disabled = True
        await inter.response.edit_message(
            content=f"✅ Carta enviada: **{carta_escolhida}**",
            view=self.view
        )

        # Avisa no canal público SEM revelar o conteúdo da carta
        await jogo.canal_origem.channel.send(
            f"🃏 **{jogo.jogadores[uid]['nome']}** enviou uma carta!"
        )

        # Todos os não-juízes jogaram?
        nao_juizes = [u for u in jogo.jogadores if u != jogo.juiz_atual]
        if len(jogo.respostas_rodada) >= len(nao_juizes):
            await jogo.canal_origem.channel.send(
                "📢 **Todos jogaram!** Agora é hora de apostar — clique abaixo:",
                view=ViewApostar()
            )

# ---------------------------------------------------------------------------
# FASE 3 — APOSTAS
# Botão público → ephemeral com as opções numeradas só para aquele jogador
# ---------------------------------------------------------------------------

class ViewApostar(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="🎯 Fazer Aposta", style=discord.ButtonStyle.green)
    async def fazer_aposta(self, inter: discord.Interaction, button: discord.ui.Button):
        uid = inter.user.id

        if uid not in jogo.jogadores:
            return await inter.response.send_message("Use `!entrar` primeiro!", ephemeral=True)
        if uid == jogo.juiz_atual:
            # Juiz clica → vê mensagem de erro ephemeral, NÃO vê as cartas
            return await inter.response.send_message(
                "❌ O Juiz não participa das apostas!", ephemeral=True
            )
        if uid not in jogo.respostas_rodada:
            return await inter.response.send_message(
                "Você não jogou uma carta esta rodada!", ephemeral=True
            )
        if uid in jogo.palpites:
            return await inter.response.send_message("✅ Você já fez sua aposta!", ephemeral=True)

        # Gera a ordem embaralhada apenas uma vez (mesma para todos)
        if not jogo.ordem_apostas:
            jogo.ordem_apostas = list(jogo.respostas_rodada.items())
            random.shuffle(jogo.ordem_apostas)

        view_aposta = discord.ui.View(timeout=90)
        view_aposta.add_item(SelectApostaEphemeral(uid, list(jogo.ordem_apostas)))

        # Ephemeral: só este jogador vê as opções numeradas
        await inter.response.send_message(
            "🕵️ **Em qual carta você acha que o Juiz vai votar?**\n*(só você está vendo):*",
            view=view_aposta,
            ephemeral=True
        )


class SelectApostaEphemeral(discord.ui.Select):
    """
    Exibe as cartas numeradas SEM revelar o dono.
    Impede apostar na própria carta.
    """
    def __init__(self, uid_apostador: int, opcoes: list[tuple]):
        self._uid_apostador = uid_apostador
        self._mapa = {str(i): dono_uid for i, (dono_uid, _) in enumerate(opcoes)}
        options = [
            discord.SelectOption(
                label=f"Opção {i+1}",
                description=txt[:100],
                value=str(i)
            )
            for i, (_, txt) in enumerate(opcoes)
        ]
        super().__init__(placeholder="Aposte em uma opção...", min_values=1, max_values=1, options=options)

    async def callback(self, inter: discord.Interaction):
        uid = self._uid_apostador

        if uid in jogo.palpites:
            return await inter.response.edit_message(content="Você já apostou!", view=None)

        dono_uid = self._mapa[self.values[0]]

        if dono_uid == uid:
            return await inter.response.send_message(
                "❌ Você não pode apostar na sua própria carta!", ephemeral=True
            )

        jogo.palpites[uid] = dono_uid

        self.disabled = True
        await inter.response.edit_message(content="🎯 Aposta registrada!", view=self.view)

        await jogo.canal_origem.channel.send(
            f"🎯 **{jogo.jogadores[uid]['nome']}** fez sua aposta!"
        )

        # Todos apostaram?
        nao_juizes = [u for u in jogo.jogadores if u != jogo.juiz_atual]
        if len(jogo.palpites) >= len(nao_juizes):
            await jogo.canal_origem.channel.send(
                "🕵️ **Todas as apostas feitas!** Juiz, hora de julgar:",
                view=ViewJulgar()
            )

# ---------------------------------------------------------------------------
# FASE 4 — JULGAMENTO
# Botão público → ephemeral com as cartas e botões de escolha só para o Juiz
# ---------------------------------------------------------------------------

class ViewJulgar(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="⚖️ Julgar Respostas  (só o Juiz)", style=discord.ButtonStyle.danger)
    async def julgar(self, inter: discord.Interaction, button: discord.ui.Button):
        if inter.user.id != jogo.juiz_atual:
            return await inter.response.send_message("❌ Apenas o Juiz pode julgar!", ephemeral=True)

        linhas = "\n".join(
            f"**Opção {i+1}:** {txt}"
            for i, (_, txt) in enumerate(jogo.ordem_apostas)
        )

        # Ephemeral: só o Juiz vê os textos das cartas
        await inter.response.send_message(
            f"📋 **TEMA:** _{jogo.carta_ativa}_\n\n{linhas}\n\nEscolha a melhor resposta:",
            view=ViewEscolhaVencedor(list(jogo.ordem_apostas)),
            ephemeral=True
        )


class ViewEscolhaVencedor(discord.ui.View):
    def __init__(self, opcoes: list[tuple]):
        super().__init__(timeout=120)
        for i, (uid_dono, _) in enumerate(opcoes):
            btn = discord.ui.Button(label=f"Opção {i+1}", style=discord.ButtonStyle.success)
            async def _cb(inter: discord.Interaction, v_uid=uid_dono):
                await self._proclamar(inter, v_uid)
            btn.callback = _cb
            self.add_item(btn)

    async def _proclamar(self, inter: discord.Interaction, vencedor_uid: int):
        num_vagas = max(1, jogo.carta_ativa.count("___"))
        jogo.jogadores[vencedor_uid]['pontos'] += num_vagas
        jogo.ultimo_vencedor = vencedor_uid

        # Confirma no ephemeral do Juiz
        for item in self.children:
            item.disabled = True
        await inter.response.edit_message(
            content=f"✅ Você escolheu **{jogo.jogadores[vencedor_uid]['nome']}**!",
            view=self
        )

        # Resultado público com revelação de autores
        res = (
            f"🏆 **{jogo.jogadores[vencedor_uid]['nome']}** venceu a rodada "
            f"com +{num_vagas} pt(s)!\n"
        )
        acertos = []
        for apostador_uid, alvo_uid in jogo.palpites.items():
            if alvo_uid == vencedor_uid:
                jogo.jogadores[apostador_uid]['pontos'] += 1
                acertos.append(f"🎯 **{jogo.jogadores[apostador_uid]['nome']}** acertou o palpite (+1 pt)!")
        if acertos:
            res += "\n".join(acertos) + "\n"

        res += "\n📖 **Revelação das cartas:**\n"
        for uid_dono, txt in jogo.ordem_apostas:
            res += f"• **{jogo.jogadores[uid_dono]['nome']}:** _{txt}_\n"

        await jogo.canal_origem.channel.send(res)

        # Reseta para a próxima rodada
        jogo.ordem_apostas = []

        await _enviar_placar(jogo.canal_origem.channel)
        fim = await verificar_vitoria()
        if not fim:
            await jogo.canal_origem.channel.send("Use `!rodada` para iniciar a próxima rodada.")

# ---------------------------------------------------------------------------
# COMANDOS
# ---------------------------------------------------------------------------

@bot.command()
async def rodada(ctx):
    if len(jogo.jogadores) < 3:
        return await ctx.send("❌ Mínimo de 3 jogadores! Use `!entrar`.")

    jogo.canal_origem     = ctx
    jogo.respostas_rodada = {}
    jogo.palpites         = {}
    jogo.ordem_apostas    = []

    uids  = list(jogo.jogadores.keys())
    pesos = [
        max(0.1,
            (1.15 if uid == jogo.ultimo_vencedor else 1.0)
            - (0.15 if uid == jogo.ultimo_juiz   else 0.0)
            )
        for uid in uids
    ]
    jogo.juiz_atual  = random.choices(uids, weights=pesos, k=1)[0]
    jogo.ultimo_juiz = jogo.juiz_atual

    opcoes = random.sample(jogo.pretas, 3)

    await ctx.send(
        f"⚖️ **{jogo.jogadores[jogo.juiz_atual]['nome']}** é o Juiz desta rodada!\n"
        f"Juiz, clique no botão abaixo para escolher o tema em privado:",
        view=ViewEscolherTema(opcoes)
    )


@bot.command()
async def placar(ctx):
    await _enviar_placar(ctx.channel)


@bot.command()
async def entrar(ctx):
    if len(jogo.jogadores) >= 10:
        return await ctx.send("❌ Jogo lotado (máx. 10 jogadores)!")
    uid = ctx.author.id
    if uid not in jogo.jogadores:
        jogo.jogadores[uid] = {"nome": ctx.author.name, "pontos": 0, "partidas": 0, "mao": []}
        await ctx.send(f"✅ **{ctx.author.name}** entrou no jogo!")
    else:
        await ctx.send("Você já está no jogo!")


@bot.command()
async def setscore(ctx, valor: int):
    if valor < 1:
        return await ctx.send("❌ Meta deve ser pelo menos 1.")
    jogo.score_vitoria = valor
    await ctx.send(f"⚙️ Meta definida: **{valor} pontos** para vencer!")


@bot.command()
async def sair(ctx):
    """Sai do jogo. Se for o Juiz da rodada atual, avisa os demais."""
    uid = ctx.author.id
    if uid not in jogo.jogadores:
        return await ctx.send("❌ Você não está no jogo.")

    nome = jogo.jogadores[uid]["nome"]
    era_juiz = (uid == jogo.juiz_atual)
    del jogo.jogadores[uid]

    # Remove cartas e palpites do jogador que saiu
    jogo.respostas_rodada.pop(uid, None)
    jogo.palpites.pop(uid, None)
    jogo.ordem_apostas = [(u, t) for u, t in jogo.ordem_apostas if u != uid]

    aviso = f"🚪 **{nome}** saiu do jogo."
    if era_juiz:
        jogo.juiz_atual = None
        aviso += "\n⚠️ O Juiz saiu! Use `!rodada` para sortear um novo Juiz e recomeçar."

    await ctx.send(aviso)


@bot.command()
@commands.has_permissions(kick_members=True)
async def expulsar(ctx, membro: discord.Member):
    """Expulsa um jogador do jogo. Requer permissão de Kick Members."""
    uid = membro.id
    if uid not in jogo.jogadores:
        return await ctx.send(f"❌ **{membro.display_name}** não está no jogo.")

    nome = jogo.jogadores[uid]["nome"]
    era_juiz = (uid == jogo.juiz_atual)
    del jogo.jogadores[uid]

    # Remove rastros do jogador expulso
    jogo.respostas_rodada.pop(uid, None)
    jogo.palpites.pop(uid, None)
    jogo.ordem_apostas = [(u, t) for u, t in jogo.ordem_apostas if u != uid]

    aviso = f"🔨 **{nome}** foi expulso do jogo por **{ctx.author.display_name}**."
    if era_juiz:
        jogo.juiz_atual = None
        aviso += "\n⚠️ O Juiz foi expulso! Use `!rodada` para sortear um novo Juiz e recomeçar."

    await ctx.send(aviso)


@expulsar.error
async def expulsar_error(ctx, error):
    if isinstance(error, commands.MissingPermissions):
        await ctx.send("❌ Você precisa ter permissão de **Expulsar Membros** para usar esse comando.")
    elif isinstance(error, commands.MemberNotFound):
        await ctx.send("❌ Membro não encontrado. Mencione o usuário com @.")
    elif isinstance(error, commands.MissingRequiredArgument):
        await ctx.send("❌ Use: `!expulsar @usuario`")


@bot.command()
async def resetar(ctx):
    """Zera pontos e mãos de todos, mantendo os jogadores na lista."""
    if not jogo.jogadores:
        return await ctx.send("❌ Nenhum jogador no jogo ainda.")

    for dados in jogo.jogadores.values():
        dados["pontos"] = 0
        dados["mao"]    = []

    jogo.respostas_rodada = {}
    jogo.palpites         = {}
    jogo.ordem_apostas    = []
    jogo.carta_ativa      = None
    jogo.juiz_atual       = None

    embed = discord.Embed(
        title="🔄 Placar Resetado!",
        description="Todos os pontos foram zerados. Use `!rodada` para começar uma nova partida.",
        color=discord.Color.red()
    )
    for dados in jogo.jogadores.values():
        embed.add_field(
            name=dados["nome"],
            value=f"✨ 0/{jogo.score_vitoria} pts  |  🏆 {dados["partidas"]} vitória(s)",
            inline=False
        )
    await ctx.send(embed=embed)


load_dotenv()
bot.run(os.getenv('DISCORD_TOKEN'))