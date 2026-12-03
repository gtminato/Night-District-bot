import discord
from discord.ext import commands, tasks
import aiohttp
import json
import os
import base64
import io
from flask import Flask, request, jsonify
from flask_cors import CORS
from threading import Thread

TOKEN = os.getenv("DISCORD_TOKEN") 
API_URL_MANUAL = "https://gtminato.github.io/Night-District-bot/data.json"

# ==========================================
# CONFIGURACIÓN DE LA API AUTOMÁTICA
# ==========================================
NOTTE_API_KEY = os.getenv("NOTTE_API_KEY")
# Endpoint de get_blox_fruits_trade_values (bloxfruitsvalues.com)
API_URL_AUTO = "https://us-prod.notte.cc/functions/ca609a40-e333-4169-9ecb-3585ce89b6cc/runs/start"
FUNCTION_ID = "ca609a40-e333-4169-9ecb-3585ce89b6cc"

CACHED_VALUES = {}
IS_UPDATING = False

# ==========================================
# SERVIDOR WEB
# ==========================================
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
        if imagen_base64:
            imagen_bytes = base64.b64decode(imagen_base64.split(',')[1])
            file = discord.File(fp=io.BytesIO(imagen_bytes), filename="trade.png")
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

# ==========================================
# BOT Y ACTUALIZACIÓN HÍBRIDA
# ==========================================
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
    
    valores_finales = {}
    
    # --- PARTE A: Obtener datos de la API Automática ---
    if NOTTE_API_KEY:
        try:
            async with aiohttp.ClientSession() as session:
                headers = {
                    "x-notte-api-key": NOTTE_API_KEY,
                    "Authorization": f"Bearer {NOTTE_API_KEY}",
                    "Content-Type": "application/json"
                }
                payload = {
                    "function_id": FUNCTION_ID,
                    "variables": {}
                }
                async with session.post(API_URL_AUTO, json=payload, headers=headers, timeout=20) as resp:
                    if resp.status == 200:
                        data = await resp.json()
                        # La API devuelve un objeto con "fruits": [...]
                        lista_frutas = data.get("fruits", [])
                        for fruta in lista_frutas:
                            nombre = fruta.get("name")
                            if nombre:
                                valores_finales[nombre] = {
                                    "value": fruta.get("value", 0),
                                    "demand": fruta.get("demand", "N/A"),
                                    "beli": fruta.get("beli", 0),
                                    "image": fruta.get("image", "")
                                }
                        print(f"API Automática: {len(valores_finales)} frutas cargadas.")
                    else:
                        print(f"Error en API Automática: {resp.status}")
        except Exception as e:
            print(f"Error conectando a la API Automática: {e}")
    else:
        print("No hay NOTTE_API_KEY, saltando API automática.")

    # --- PARTE B: Sobrescribir con TUS datos manuales (data.json) ---
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(API_URL_MANUAL, timeout=10) as resp:
                if resp.status == 200:
                    data_manual = await resp.json()
                    for item in data_manual:
                        nombre = item.get("name")
                        if nombre:
                            # SOBRESCRIBE o AGREGA lo que tú tengas en tu JSON
                            valores_finales[nombre] = {
                                "value": item.get("value", 0),
                                "demand": item.get("demand", "N/A"),
                                "beli": item.get("beli", 0),
                                "image": item.get("image", "")
                            }
                    print(f"Datos manuales aplicados. Total final: {len(valores_finales)} frutas.")
    except Exception as e:
        print(f"Error cargando datos manuales: {e}")

    # Si por alguna razón ambas fuentes fallan, usamos respaldo
    if not valores_finales:
        valores_finales = {
            "Dragon East": {"value": 3000000000, "demand": "10/10", "beli": 15000000, "image": ""}
        }
        print("Usando datos de respaldo por fallo total.")

    CACHED_VALUES = valores_finales
    IS_UPDATING = False

# (El resto de comandos /trade y TradeView se mantienen igual que en tu código anterior)
# ... Pega aquí tus funciones get_fruit_choices, fruit_autocomplete y el comando /trade ...

@bot.event
async def on_ready():
    print(f"Bot conectado como {bot.user}")
    if not update_values.is_running(): 
        update_values.start()

keep_alive()
if __name__ == "__main__": bot.run(TOKEN)
