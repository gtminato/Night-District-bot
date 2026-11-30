import discord
from discord import app_commands
from discord.ext import commands, tasks
import aiohttp
import json
import os
from flask import Flask
from threading import Thread

# ==========================================
# CONFIGURACIÓN
# ==========================================
TOKEN = os.getenv("DISCORD_TOKEN") 
# ¡ENLACE YA CONFIGURADO CON TU REPOSITORIO!
API_URL = "https://gtminato.github.io/Night-District-bot/data.json"

# Datos de respaldo por si GitHub falla
FALLBACK_VALUES = {
    "Dragon East": {"value": 3000000000, "demand": "10/10", "beli": 15000000, "image": ""},
    "Kitsune": {"value": 2800000000, "demand": "10/10", "beli": 8000000, "image": ""},
    "Leopard": {"value": 1500000000, "demand": "9/10", "beli": 5000000, "image": ""}
}

CACHED_VALUES = {}
LAST_UPDATE = None
IS_UPDATING = False

# ==========================================
# SERVIDOR WEB (Para que Render no apague el bot)
# ==========================================
app = Flask('')

@app.route('/')
def home():
    return "Bot activo"

def run_flask():
    port = int(os.getenv("PORT", 8080))
    app.run(host='0.0.0.0', port=port)

def keep_alive():
    t = Thread(target=run_flask)
    t.start()

# ==========================================
# BOT Y COMANDOS
# ==========================================
class MyBot(commands.Bot):
    def __init__(self):
        intents = discord.Intents.default()
        super().__init__(command_prefix="!", intents=intents)

    async def setup_hook(self):
        await self.tree.sync()
        print("Comandos sincronizados.")

bot = MyBot()

@tasks.loop(minutes=30)
async def update_values():
    global CACHED_VALUES, LAST_UPDATE, IS_UPDATING
    if IS_UPDATING: return
    IS_UPDATING = True
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(API_URL, timeout=10) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    CACHED_VALUES = {item["name"]: item for item in data}
                    LAST_UPDATE = discord.utils.utcnow()
                    print("Datos actualizados desde GitHub.")
                else:
                    CACHED_VALUES = FALLBACK_VALUES.copy()
    except Exception as e:
        print(f"Error: {e}")
        CACHED_VALUES = FALLBACK_VALUES.copy()
    finally:
        IS_UPDATING = False

def get_fruit_choices():
    return list(CACHED_VALUES.keys()) if CACHED_VALUES else list(FALLBACK_VALUES.keys())

async def fruit_autocomplete(interaction: discord.Interaction, current: str):
    return [app_commands.Choice(name=f, value=f) for f in get_fruit_choices() if current.lower() in f.lower()][:25]

@bot.tree.command(name="trade", description="Calcula un intercambio de Blox Fruits")
@app_commands.describe(
    ofrezco1="Item que ofreces", ofrezco2="Item que ofreces", ofrezco3="Item que ofreces", ofrezco4="Item que ofreces",
    busco1="Item que buscas", busco2="Item que buscas", busco3="Item que buscas", busco4="Item que buscas"
)
@app_commands.autocomplete(
    ofrezco1=fruit_autocomplete, ofrezco2=fruit_autocomplete, ofrezco3=fruit_autocomplete, ofrezco4=fruit_autocomplete,
    busco1=fruit_autocomplete, busco2=fruit_autocomplete, busco3=fruit_autocomplete, busco4=fruit_autocomplete
)
async def trade(interaction: discord.Interaction, ofrezco1: str, busco1: str, ofrezco2: str = None, ofrezco3: str = None, ofrezco4: str = None, busco2: str = None, busco3: str = None, busco4: str = None):
    await interaction.response.defer()
    data_source = CACHED_VALUES if CACHED_VALUES else FALLBACK_VALUES
    ofrezco_list = [f for f in [ofrezco1, ofrezco2, ofrezco3, ofrezco4] if f]
    busco_list = [f for f in [busco1, busco2, busco3, busco4] if f]
    
    total_ofrezco = sum(data_source.get(f, {}).get("value", 0) for f in ofrezco_list)
    total_busco = sum(data_source.get(f, {}).get("value", 0) for f in busco_list)

    detalles_ofrezco = [f"**{f}** ({data_source.get(f, {}).get('value', 0):,})" for f in ofrezco_list]
    detalles_busco = [f"**{f}** ({data_source.get(f, {}).get('value', 0):,})" for f in busco_list]

    if total_ofrezco == 0 or total_busco == 0:
        resultado = "Datos insuficientes"
        color = discord.Color.light_grey()
    else:
        dif = abs(total_ofrezco - total_busco)
        mayor = max(total_ofrezco, total_busco)
        porc = (dif / mayor) * 100
        if porc <= 40: 
            resultado = f"**[ JUSTO ]** - Diferencia: {porc:.1f}%"
            color = discord.Color.gold()
        elif total_ofrezco > total_busco: 
            resultado = f"**[ WIN ]** - Diferencia: {porc:.1f}%"
            color = discord.Color.green()
        else: 
            resultado = f"**[ LOSE ]** - Diferencia: {porc:.1f}%"
            color = discord.Color.red()

    embed = discord.Embed(title="Intercambio de Blox Fruits", description=f"**Resultado:** {resultado}", color=color)
    embed.add_field(name="-> Ofreces", value="\n".join(detalles_ofrezco) or "Nada", inline=False)
    embed.add_field(name="-> Buscas", value="\n".join(detalles_busco) or "Nada", inline=False)
    embed.add_field(name="Total Ofrecido", value=f"{total_ofrezco:,}", inline=True)
    embed.add_field(name="Total Buscado", value=f"{total_busco:,}", inline=True)
    
    if busco_list:
        img = data_source.get(busco_list[0], {}).get("image")
        if img: embed.set_thumbnail(url=img)
    
    view = TradeView(interaction.user)
    await interaction.followup.send(embed=embed, view=view)

class TradeView(discord.ui.View):
    def __init__(self, author):
        super().__init__(timeout=300)
        self.author = author
    @discord.ui.button(label="Aceptar Tradeo", style=discord.ButtonStyle.green)
    async def accept(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user == self.author:
            await interaction.response.send_message("No puedes aceptar tu propio tradeo.", ephemeral=True)
        else:
            await interaction.response.send_message(f"{interaction.user.mention} ha aceptado el tradeo de {self.author.mention}.", ephemeral=False)
            self.stop()

@bot.event
async def on_ready():
    if not update_values.is_running(): 
        update_values.start()

keep_alive()
if __name__ == "__main__": bot.run(TOKEN)