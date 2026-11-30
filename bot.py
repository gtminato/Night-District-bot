import discord
from discord import app_commands
from discord.ext import commands, tasks
import aiohttp
import json
import os
import base64
from flask import Flask, request, jsonify
from flask_cors import CORS
from threading import Thread

TOKEN = os.getenv("DISCORD_TOKEN") 
API_URL = "https://gtminato.github.io/Night-District-bot/data.json"

ID_CANAL_TRADES = 1572099665162407966 

FALLBACK_VALUES = {
    "Dragon East": {"value": 3000000000, "demand": "10/10", "beli": 15000000, "image": ""}
}
CACHED_VALUES = {}
IS_UPDATING = False

app = Flask('')
CORS(app) 

@app.route('/')
def home():
    return "Bot activo"

@app.route('/api/trade', methods=['POST'])
def recibir_trade():
    data = request.json
    usuario_nombre = data.get('usuario', '').strip()
    embed_data = data.get('embed', {})
    imagen_base64 = data.get('imagen_collage', '')

    canal = bot.get_channel(ID_CANAL_TRADES)
    if not canal:
        return jsonify({"error": "Canal no encontrado"}), 404

    miembro = discord.utils.find(lambda m: m.name.lower() == usuario_nombre.lower(), canal.guild.members)
    mencion = miembro.mention if miembro else f"**{usuario_nombre}**"

    embed = discord.Embed(title=embed_data['title'], color=embed_data['color'])
    for field in embed_data['fields']:
        embed.add_field(name=field['name'], value=field['value'], inline=False)
    embed.set_footer(text=embed_data['footer'])

    import asyncio
    
    async def enviar():
        # Si hay imagen collage, la mandamos
        if imagen_base64:
            # Convertimos el texto base64 a archivo real
            imagen_bytes = base64.b64decode(imagen_base64.split(',')[1])
            file = discord.File(fp=__import__('io').BytesIO(imagen_bytes), filename="trade.png")
            embed.set_image(url="attachment://trade.png")
            await canal.send(content=f"¡Nuevo tradeo propuesto por {mencion}!", embed=embed, file=file)
        else:
            await canal.send(content=f"¡Nuevo tradeo propuesto por {mencion}!", embed=embed)

    asyncio.run_coroutine_threadsafe(enviar(), bot.loop)
    return jsonify({"success": True}), 200

def run_flask():
    port = int(os.getenv("PORT", 8080))
    app.run(host='0.0.0.0', port=port)

def keep_alive():
    t = Thread(target=run_flask)
    t.start()

class MyBot(commands.Bot):
    def __init__(self):
        intents = discord.Intents.default()
        super().__init__(command_prefix="!", intents=intents)
    async def setup_hook(self):
        await self.tree.sync()

bot = MyBot()

@tasks.loop(minutes=30)
async def update_values():
    global CACHED_VALUES, IS_UPDATING
    if IS_UPDATING: return
    IS_UPDATING = True
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(API_URL, timeout=10) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    CACHED_VALUES = {item["name"]: item for item in data}
    except Exception as e:
        print(f"Error: {e}")
    finally:
        IS_UPDATING = False

@bot.event
async def on_ready():
    if not update_values.is_running(): 
        update_values.start()

keep_alive()
if __name__ == "__main__": bot.run(TOKEN)
