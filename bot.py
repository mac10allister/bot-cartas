import discord
from discord import app_commands
import random
import os
import json
import string
from datetime import datetime, timedelta

# --- CONFIGURACIÓN DE FLASK (MANTENER VIVO) ---
from flask import Flask
from threading import Thread

app = Flask('')

@app.route('/')
def home():
    return "¡El bot está activo!"

def run():
    app.run(host='0.0.0.0', port=8080)

def mantener_vivo():
    t = Thread(target=run)
    t.start()

mantener_vivo()

# ==========================================
# CÓDIGO DEL BOT DE CARTAS
# ==========================================

# Se lee el token de forma segura desde las variables de entorno de la nube
TOKEN = os.getenv('DISCORD_TOKEN')
TIEMPO_DROPS_MINUTOS = 10
ID_USUARIO_VIP = 1503553835811999792  # Tu ID configurado

PROBABILIDADES = {
    '1g': 60,
    '2g': 30,
    '3g': 10
}

intents = discord.Intents.default()

class BotCartas(discord.Client):
    def __init__(self):
        super().__init__(intents=intents)
        self.tree = app_commands.CommandTree(self)

    async def setup_hook(self):
        await self.tree.sync()

client = BotCartas()

# Archivos de datos y estructuras
inventarios = {}
usuarios_datos = {}
inventario_bot = []
marketplace_ofertas = {}
inventario_packs = {}  # Estructura: {user_id_str: [{"tipo": "ultimate", "codigo": "ULT2.abc12"}, ...]}

if os.path.exists('inventarios.json'):
    with open('inventarios.json', 'r') as f:
        try: inventarios = json.load(f)
        except: inventarios = {}

if os.path.exists('usuarios.json'):
    with open('usuarios.json', 'r') as f:
        try: usuarios_datos = json.load(f)
        except: usuarios_datos = {}

if os.path.exists('inventario_bot.json'):
    with open('inventario_bot.json', 'r') as f:
        try: inventario_bot = json.load(f)
        except: inventario_bot = []

if os.path.exists('marketplace.json'):
    with open('marketplace.json', 'r') as f:
        try: marketplace_ofertas = json.load(f)
        except: marketplace_ofertas = {}

if os.path.exists('inventario_packs.json'):
    with open('inventario_packs.json', 'r') as f:
        try: inventario_packs = json.load(f)
        except: inventario_packs = {}

def guardar_todo():
    with open('inventarios.json', 'w') as f:
        json.dump(inventarios, f)
    with open('usuarios.json', 'w') as f:
        json.dump(usuarios_datos, f)
    with open('inventario_bot.json', 'w') as f:
        json.dump(inventario_bot, f)
    with open('marketplace.json', 'w') as f:
        json.dump(marketplace_ofertas, f)
    with open('inventario_packs.json', 'w') as f:
        json.dump(inventario_packs, f)

# --- FUNCIONES DE LÓGICA ---

def generar_codigo_serie(nombre_carta, rareza):
    palabras = nombre_carta.split()
    iniciales = "".join([p[0].upper() for p in palabras])
    numero_rareza = rareza.replace('g', '').upper()
    prefijo = f"{iniciales}{numero_rareza}"
    caracteres = string.ascii_lowercase + string.digits
    aleatorio = "".join(random.choices(caracteres, k=5))
    return f"{prefijo}.{aleatorio}"

def generar_codigo_mercado():
    return "".join(random.choices(string.ascii_uppercase + string.digits, k=6))

def generar_codigo_pack(tipo_pack):
    prefijo = tipo_pack[:3].upper()
    aleatorio = "".join(random.choices(string.ascii_lowercase + string.digits, k=5))
    return f"{prefijo}.{aleatorio}"

def obtener_carta_por_rareza(rareza):
    cartas_disponibles = []
    ruta_cartas = os.path.join(os.getcwd(), 'cartas')
    
    if not os.path.exists(ruta_cartas):
        return None, None

    for archivo in os.listdir(ruta_cartas):
        if (archivo.endswith('.png') or archivo.endswith('.jpg') or archivo.endswith('.jpeg')) and f'_{rareza}' in archivo:
            nombre_limpio = archivo.split('_')[0].title()
            cartas_disponibles.append((nombre_limpio, archivo))
            
    if not cartas_disponibles:
        return None, None

    return random.choice(cartas_disponibles)

def sacar_carta_inventario_bot(rareza):
    for carta in inventario_bot:
        if carta.get("rareza") == rareza:
            inventario_bot.remove(carta)
            guardar_todo()
            return carta.get("nombre"), carta.get("archivo"), carta.get("codigo")
    
    nombre, archivo = obtener_carta_por_rareza(rareza)
    if not nombre:
        return "Desconocido", "default.png", generar_codigo_serie("Desconocido", rareza)
    return nombre, archivo, generar_codigo_serie(nombre, rareza)

def detectar_equipo_desde_archivo(archivo):
    partes = archivo.split('_')
    if len(partes) >= 3:
        equipo_detectado = partes[1].title()
        if "Emiliano" in partes[0].title() or "Martinez" in partes[0].title():
            return "Seleccion Argentina"
        return equipo_detectado
    return "Desconocido"

# --- VISTAS INTERACTIVAS PARA EL INVENTARIO Y FILTROS/BÚSQUEDA ---

class ModalBusquedaInventario(discord.ui.Modal, title="Buscar en el Inventario"):
    filtro_deportista = discord.ui.TextInput(
        label="Nombre del Deportista", 
        placeholder="Ej: Emiliano Martinez (opcional)", 
        required=False
    )
    filtro_equipo = discord.ui.TextInput(
        label="Equipo", 
        placeholder="Ej: Seleccion Argentina, Aston Villa (opcional)", 
        required=False
    )
    filtro_copia = discord.ui.TextInput(
        label="Número de Copia", 
        placeholder="Ej: 1 (opcional)", 
        required=False
    )

    def __init__(self, target_user_id_str, target_user_name):
        super().__init__()
        self.target_user_id_str = target_user_id_str
        self.target_user_name = target_user_name

    async def on_submit(self, interaction: discord.Interaction):
        cartas = inventarios.get(self.target_user_id_str, [])
        if not cartas:
            await interaction.response.send_message(f"🃏 El inventario de **{self.target_user_name}** está vacío.", ephemeral=True)
            return

        dep_buscado = self.filtro_deportista.value.strip().lower()
        eq_buscado = self.filtro_equipo.value.strip().lower()
        copia_buscada = self.filtro_copia.value.strip()

        cartas_filtradas = []
        for c in cartas:
            nombre_c = c.get('nombre', '').lower()
            archivo_c = c.get('archivo', '')
            eq_c = detectar_equipo_desde_archivo(archivo_c).lower()
            copia_c = str(c.get('copia', 1))

            match = True
            if dep_buscado and dep_buscado not in nombre_c:
                match = False
            if eq_buscado and eq_buscado not in eq_c:
                match = False
            if copia_buscada and copia_buscada != copia_c:
                match = False

            if match:
                cartas_filtradas.append(c)

        if not cartas_filtradas:
            await interaction.response.send_message("❌ No se encontraron cartas con esos criterios de búsqueda.", ephemeral=True)
            return

        embed = discord.Embed(title=f"🔍 Resultado de Búsqueda en {self.target_user_name}", color=discord.Color.gold())
        descripcion = ""
        for c in cartas_filtradas[:20]:
            eq = detectar_equipo_desde_archivo(c.get('archivo', ''))
            estrellas = "⭐" if c['rareza'] == '1g' else ("⭐⭐" if c['rareza'] == '2g' else "⭐⭐⭐")
            descripcion += f"• **{c['nombre']}** ({eq}) {estrellas} | Copia #{c['copia']} | 🔑 `{c['codigo']}`\n"

        embed.description = descripcion
        if len(cartas_filtradas) > 20:
            embed.set_footer(text=f"Mostrando 20 de {len(cartas_filtradas)} cartas encontradas.")
        else:
            embed.set_footer(text=f"Total encontradas: {len(cartas_filtradas)}")

        await interaction.response.send_message(embed=embed, ephemeral=True)

class VistaInventario(discord.ui.View):
    def __init__(self, target_user_id_str, target_user_name):
        super().__init__(timeout=180)
        self.target_user_id_str = target_user_id_str
        self.target_user_name = target_user_name

    @discord.ui.button(label="Por Equipo", emoji="🏎️", style=discord.ButtonStyle.primary)
    async def ordenar_equipo(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.mostrar_cartas_ordenadas(interaction, "equipo")

    @discord.ui.button(label="Por Copia", emoji="🔢", style=discord.ButtonStyle.primary)
    async def ordenar_copia(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.mostrar_cartas_ordenadas(interaction, "copia")

    @discord.ui.button(label="Por Deportista", emoji="👤", style=discord.ButtonStyle.primary)
    async def ordenar_deportista(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.mostrar_cartas_ordenadas(interaction, "deportista")

    @discord.ui.button(label="🔍 Buscar Específico", emoji="🔎", style=discord.ButtonStyle.secondary)
    async def boton_buscar(self, interaction: discord.Interaction, button: discord.ui.Button):
        modal = ModalBusquedaInventario(self.target_user_id_str, self.target_user_name)
        await interaction.response.send_modal(modal)

    @discord.ui.button(label="Mochila", emoji="🎒", style=discord.ButtonStyle.success)
    async def ver_mochila(self, interaction: discord.Interaction, button: discord.ui.Button):
        packs = inventario_packs.get(self.target_user_id_str, [])
        if not packs:
            await interaction.response.send_message(f"🎒 La mochila de packs de **{self.target_user_name}** está vacía.", ephemeral=True)
            return

        embed = discord.Embed(title=f"🎒 Mochila de Packs de {self.target_user_name}", description="Usa `/usar codigo:[código]` para abrirlos.", color=discord.Color.green())
        descripcion = ""
        for item in packs:
            tipo = item["tipo"].capitalize()
            codigo = item["codigo"]
            extra = f" | Equipo: {item['equipo']}" if item.get("equipo") else ""
            descripcion += f"📦 **Pack {tipo}**{extra}\n🔑 Código: `{codigo}`\n\n"

        embed.description = descripcion
        await interaction.response.edit_message(embed=embed, view=self)

    async def mostrar_cartas_ordenadas(self, interaction: discord.Interaction, criterio: str):
        cartas = inventarios.get(self.target_user_id_str, [])
        if not cartas:
            await interaction.response.send_message(f"🃏 Las sección de cartas de **{self.target_user_name}** está vacía.", ephemeral=True)
            return

        if criterio == "equipo":
            cartas_ordenadas = sorted(
                cartas, 
                key=lambda c: (
                    detectar_equipo_desde_archivo(c.get('archivo', '')).lower(),
                    c.get('nombre', '').lower(),
                    c.get('copia', 1)
                )
            )
            titulo_criterio = "Ordenadas por Equipo"
        elif criterio == "copia":
            cartas_ordenadas = sorted(
                cartas, 
                key=lambda c: (
                    c.get('copia', 1),
                    c.get('nombre', '').lower()
                )
            )
            titulo_criterio = "Ordenadas por Copia (menor a mayor)"
        else:
            cartas_ordenadas = sorted(
                cartas, 
                key=lambda c: (
                    c.get('nombre', '').lower(),
                    c.get('copia', 1)
                )
            )
            titulo_criterio = "Ordenadas por Deportista"

        embed = discord.Embed(title=f"🃏 Cartas de {self.target_user_name} ({titulo_criterio})", color=discord.Color.blue())
        descripcion = ""
        
        for c in cartas_ordenadas[:20]:
            eq = detectar_equipo_desde_archivo(c.get('archivo', ''))
            estrellas = "⭐" if c['rareza'] == '1g' else ("⭐⭐" if c['rareza'] == '2g' else "⭐⭐⭐")
            descripcion += f"• **{c['nombre']}** ({eq}) {estrellas} | Copia #{c['copia']} | 🔑 `{c['codigo']}`\n"
        
        embed.description = descripcion if descripcion else "No hay cartas."
        if len(cartas_ordenadas) > 20:
            embed.set_footer(text=f"Mostrando 20 de {len(cartas_ordenadas)} cartas. • {titulo_criterio}")
        else:
            embed.set_footer(text=titulo_criterio)
        
        await interaction.response.edit_message(embed=embed, view=self)

# --- COMANDOS DE BARRA ---

@client.tree.command(name="drop", description="Hace aparecer un sobre de cartas aleatorio.")
@app_commands.checks.cooldown(1, 600.0, key=lambda i: i.user.id)
async def drop_manual(interaction: discord.Interaction):
    rareza = random.choices(list(PROBABILIDADES.keys()), weights=list(PROBABILIDADES.values()), k=1)[0]
    nombre_carta, archivo_img = obtener_carta_por_rareza(rareza)
    
    if not nombre_carta:
        await interaction.response.send_message("⚠️ No se pudo generar el drop.", ephemeral=True)
        return

    estrellas = "⭐" if rareza == '1g' else ("⭐⭐" if rareza == '2g' else "⭐⭐⭐")
    
    embed = discord.Embed(
        title="¡Un sobre ha aparecido! 🎁",
        description=f"¡Reacciona con 🧤 para reclamar la carta!",
        color=discord.Color.gold()
    )
    embed.add_field(name="Rareza", value=estrellas, inline=False)
    embed.set_footer(text=f"rareza_code:{rareza}")
    
    await interaction.response.send_message(embed=embed)
    mensaje = await interaction.original_response()
    await mensaje.add_reaction('🧤')

@drop_manual.error
async def drop_manual_error(interaction: discord.Interaction, error: app_commands.AppCommandError):
    if isinstance(error, app_commands.CommandOnCooldown):
        minutos_restantes = round(error.retry_after / 60, 1)
        await interaction.response.send_message(f"⏳ Debes esperar **{minutos_restantes} minutos** para pedir otro drop.", ephemeral=True)

@client.tree.command(name="daily", description="Reclama tu recompensa diaria (cada 12 horas).")
async def daily(interaction: discord.Interaction):
    user_id_str = str(interaction.user.id)
    ahora = datetime.now()

    if user_id_str not in usuarios_datos:
        usuarios_datos[user_id_str] = {"fecha_inicio": ahora.strftime("%d/%m/%Y"), "dinero": 0, "tickets": 0, "racha": 1, "ultimo_daily": None}

    datos = usuarios_datos[user_id_str]
    ultimo_daily_str = datos.get("ultimo_daily")

    if ultimo_daily_str:
        ultimo_daily = datetime.fromisoformat(ultimo_daily_str)
        if ahora < ultimo_daily + timedelta(hours=12):
            t = (ultimo_daily + timedelta(hours=12)) - ahora
            await interaction.response.send_message(f"⏳ Debes esperar {int(t.total_seconds()//3600)}h y {int((t.total_seconds()%3600)//60)}m para otro daily.", ephemeral=True)
            return

    datos["ultimo_daily"] = ahora.isoformat()
    if ultimo_daily_str and ahora - datetime.fromisoformat(ultimo_daily_str) <= timedelta(hours=36):
        datos["racha"] = datos.get("racha", 1) + 1
    else:
        datos["racha"] = 1

    rareza_elegida = random.choice(['1g', '2g', '3g'])
    nombre_carta, archivo_img = obtener_carta_por_rareza(rareza_elegida)
    
    if user_id_str not in inventarios: inventarios[user_id_str] = []
    num_copia = sum(1 for c in inventarios[user_id_str] if c.get("nombre") == nombre_carta) + 1
    codigo_serie = generar_codigo_serie(nombre_carta, rareza_elegida)
    
    inventarios[user_id_str].append({"nombre": nombre_carta, "rareza": rareza_elegida, "archivo": archivo_img, "codigo": codigo_serie, "copia": num_copia})
    
    t_ganados = random.randint(18, 20)
    d_ganados = random.randint(1500, 1800)
    datos["tickets"] += t_ganados
    datos["dinero"] += d_ganados
    guardar_todo()

    estrellas = "⭐" if rareza_elegida == '1g' else ("⭐⭐" if rareza_elegida == '2g' else "⭐⭐⭐")
    embed = discord.Embed(title="🎁 ¡Recompensa Daily Reclamada!", color=discord.Color.green())
    embed.add_field(name="Carta", value=f"**{nombre_carta}** {estrellas} (`{codigo_serie}`)", inline=False)
    embed.add_field(name="Tickets 🎟️", value=f"+{t_ganados}", inline=True)
    embed.add_field(name="Dinero 🔄", value=f"+{d_ganados}", inline=True)
    
    file = discord.File(os.path.join(os.getcwd(), 'cartas', archivo_img), filename=archivo_img)
    embed.set_image(url=f"attachment://{archivo_img}")
    await interaction.response.send_message(embed=embed, file=file)

@client.tree.command(name="weekly", description="Reclama tu bono semanal de packs (cada 7 días).")
@app_commands.checks.cooldown(1, 604800.0, key=lambda i: i.user.id)
async def weekly(interaction: discord.Interaction):
    user_id = interaction.user.id
    user_id_str = str(user_id)
    ahora = datetime.now()

    if user_id_str not in usuarios_datos:
        usuarios_datos[user_id_str] = {"fecha_inicio": ahora.strftime("%d/%m/%Y"), "dinero": 0, "tickets": 0, "racha": 1}

    if user_id_str not in inventario_packs: 
        inventario_packs[user_id_str] = []

    if user_id == ID_USUARIO_VIP:
        packs_a_dar = [
            {"tipo": "legendary"}, {"tipo": "legendary"}, {"tipo": "legendary"},
            {"tipo": "ultimate"}, {"tipo": "ultimate"},
            {"tipo": "supreme"}
        ]
        mensaje_embed = "¡Has recibido tu lote semanal VIP (3x Legendary, 2x Ultimate, 1x Supreme) en tu mochila! ✨"
    else:
        packs_a_dar = [
            {"tipo": "deluxe"}, {"tipo": "deluxe"},
            {"tipo": "dibu"},
            {"tipo": "supreme"}, {"tipo": "supreme"}
        ]
        mensaje_embed = "Has recibido tu lote semanal gratuito de packs en tu mochila (2x Deluxe, 1x Dibu, 2x Supreme). ¡Revisa tu mochila!"

    for p_info in packs_a_dar:
        tipo = p_info["tipo"]
        cod_pack = generar_codigo_pack(tipo)
        item_pack = {"tipo": tipo, "codigo": cod_pack}
        if "equipo" in p_info:
            item_pack["equipo"] = p_info["equipo"]
        inventario_packs[user_id_str].append(item_pack)

    guardar_todo()

    embed = discord.Embed(
        title="🗓️ ¡Recompensa Weekly Reclamada!", 
        description=mensaje_embed, 
        color=discord.Color.purple()
    )
    await interaction.response.send_message(embed=embed, ephemeral=False)

@weekly.error
async def weekly_error(interaction: discord.Interaction, error: app_commands.AppCommandError):
    if isinstance(error, app_commands.CommandOnCooldown):
        dias_restantes = round(error.retry_after / 86400, 1)
        await interaction.response.send_message(f"⏳ Ya has reclamado tu weekly. Debes esperar **{dias_restantes} días** para volver a reclamarlo.", ephemeral=True)

@client.tree.command(name="return", description="Reembolsa una carta a cambio de dinero.")
@app_commands.describe(codigo="Código único de la carta a reembolsar")
async def return_card(interaction: discord.Interaction, codigo: str):
    user_id_str = str(interaction.user.id)
    if user_id_str not in inventarios or not inventarios[user_id_str]:
        await interaction.response.send_message("❌ Tu inventario está vacío.", ephemeral=True)
        return

    carta_encontrada = None
    for carta in inventarios[user_id_str]:
        if carta.get("codigo").lower() == codigo.lower():
            carta_encontrada = carta
            break

    if not carta_encontrada:
        await interaction.response.send_message("❌ No tienes ninguna carta con ese código.", ephemeral=True)
        return

    inventarios[user_id_str].remove(carta_encontrada)
    rareza = carta_encontrada.get("rareza")
    reintegro = 500 if rareza == '1g' else (5000 if rareza == '2g' else 10000)
    
    if user_id_str not in usuarios_datos: usuarios_datos[user_id_str] = {"dinero": 0, "tickets": 0}
    usuarios_datos[user_id_str]["dinero"] = usuarios_datos[user_id_str].get("dinero", 0) + reintegro

    inventario_bot.append(carta_encontrada)
    guardar_todo()

    await interaction.response.send_message(f"♻️ ¡Has reembolsado la carta `{codigo}` ({carta_encontrada['nombre']}) por **{reintegro} 🔄**! La carta pasó al bot.", ephemeral=False)

@client.tree.command(name="inventario", description="Muestra tu inventario o el de otro coleccionista públicamente con botones para ordenar y buscar.")
@app_commands.describe(usuario="El usuario cuyo inventario deseas ver (opcional)")
async def inventario(interaction: discord.Interaction, usuario: discord.User = None):
    objetivo = usuario if usuario else interaction.user
    user_id_str = str(objetivo.id)
    
    cartas = inventarios.get(user_id_str, [])
    packs = inventario_packs.get(user_id_str, [])

    if not cartas and not packs:
        await interaction.response.send_message(f"🎒 El inventario y la mochila de **{objetivo.name}** están completamente vacíos.", ephemeral=False)
        return

    embed = discord.Embed(
        title=f"🎒 Inventario General de {objetivo.name}", 
        description="Usa los botones de abajo para organizar las **Cartas** por **Equipo**, **Copia**, **Deportista**, realizar una **Búsqueda Personalizada**, o revisar la **Mochila** (🎒).", 
        color=discord.Color.blue()
    )
    
    view = VistaInventario(user_id_str, objetivo.name)
    await interaction.response.send_message(embed=embed, view=view, ephemeral=False)

@client.tree.command(name="usar", description="Abre un pack de tu mochila usando su código único.")
@app_commands.describe(
    codigo="Código único del pack en tu mochila",
    equipo="Equipo opcional si abres un pack Ultimate",
    deportista="Nombre del deportista obligatorio solo si abres un pack Legendary"
)
async def usar_pack(interaction: discord.Interaction, codigo: str, equipo: str = None, deportista: str = None):
    user_id_str = str(interaction.user.id)
    codigo = codigo.upper().strip()

    if user_id_str not in inventario_packs or not inventario_packs[user_id_str]:
        await interaction.response.send_message("❌ Tu mochila está vacía.", ephemeral=True)
        return

    pack_encontrado = None
    for item in inventario_packs[user_id_str]:
        if item.get("codigo").upper() == codigo:
            pack_encontrado = item
            break

    if not pack_encontrado:
        await interaction.response.send_message("❌ No tienes ningún pack con ese código en tu mochila.", ephemeral=True)
        return

    tipo = pack_encontrado["tipo"]

    if tipo == 'legendary' and (not equipo or not deportista):
        await interaction.response.send_message("❌ Este es un pack Legendary y requiere que especifiques tanto el `equipo` como el `deportista`.", ephemeral=True)
        return

    inventario_packs[user_id_str].remove(pack_encontrado)
    if user_id_str not in inventarios: 
        inventarios[user_id_str] = []

    cartas_obtenidas = []

    if tipo == 'dibu':
        es_suerte = random.random() < 0.3
        composicion = ['1g','1g','1g','2g','2g'] if es_suerte else ['1g','1g','1g','1g','2g']
        for r in composicion:
            nom, arch, cod = sacar_carta_inventario_bot(r)
            cop = sum(1 for c in inventarios[user_id_str] if c["nombre"] == nom) + 1
            cartas_obtenidas.append({"nombre": nom, "rareza": r, "archivo": arch, "codigo": cod, "copia": cop})

    elif tipo == 'deluxe':
        composicion = ['2g','2g','2g','1g','1g']
        for r in composicion:
            nom, arch, cod = sacar_carta_inventario_bot(r)
            cop = sum(1 for c in inventarios[user_id_str] if c["nombre"] == nom) + 1
            cartas_obtenidas.append({"nombre": nom, "rareza": r, "archivo": arch, "codigo": cod, "copia": cop})

    elif tipo == 'supreme':
        nom, arch, cod = sacar_carta_inventario_bot('3g')
        cop = sum(1 for c in inventarios[user_id_str] if c["nombre"] == nom) + 1
        cartas_obtenidas.append({"nombre": nom, "rareza": '3g', "archivo": arch, "codigo": cod, "copia": cop})

    elif tipo == 'ultimate':
        ruta_cartas = os.path.join(os.getcwd(), 'cartas')
        cartas_disponibles = []

        if os.path.exists(ruta_cartas):
            for archivo in os.listdir(ruta_cartas):
                if (archivo.endswith('.png') or archivo.endswith('.jpg') or archivo.endswith('.jpeg')):
                    if not equipo or (equipo.lower() in archivo.lower()):
                        partes = archivo.split('_')
                        if len(partes) >= 3:
                            nombre_limpio = partes[0].title()
                            rareza = partes[-1].replace('.png','').replace('.jpg','').lower()
                            cartas_disponibles.append((nombre_limpio, archivo, rareza))

        composicion = [random.choice(['2g','3g']) for _ in range(5)]
        for r in composicion:
            filtradas_por_rareza = [c for c in cartas_disponibles if c[2] == r]
            if filtradas_por_rareza:
                nom, arch, rareza_encontrada = random.choice(filtradas_por_rareza)
            elif cartas_disponibles:
                nom, arch, rareza_encontrada = random.choice(cartas_disponibles)
            else:
                nom, arch = obtener_carta_por_rareza(r)
                rareza_encontrada = r
            
            cod = generar_codigo_serie(nom, rareza_encontrada)
            cop = sum(1 for c in inventarios[user_id_str] if c["nombre"] == nom) + 1
            cartas_obtenidas.append({"nombre": nom, "rareza": rareza_encontrada, "archivo": arch, "codigo": cod, "copia": cop})

    elif tipo == 'legendary':
        composicion = ['3g', '3g', random.choice(['1g','2g']), random.choice(['1g','2g']), '2g']
        random.shuffle(composicion)
        for r in composicion:
            nom, arch = deportista.title(), f"{deportista.lower()}_{equipo.lower()}_{r}.png"
            cod = generar_codigo_serie(nom, r)
            cop = sum(1 for c in inventarios[user_id_str] if c["nombre"] == nom) + 1
            cartas_obtenidas.append({"nombre": nom, "rareza": r, "archivo": arch, "codigo": cod, "copia": cop})

    inventarios[user_id_str].extend(cartas_obtenidas)
    guardar_todo()

    nombres_resumen = ", ".join([f"**{c['nombre']}** ({c['rareza']})" for c in cartas_obtenidas])
    embed = discord.Embed(title=f"📦 ¡Pack {tipo.capitalize()} Abierto!", description=f"Has abierto el pack `{codigo}` y obtenido:\n{nombres_resumen}", color=discord.Color.green())
    await interaction.response.send_message(embed=embed, ephemeral=False)

@client.tree.command(name="shop", description="Muestra la tienda de packs Dibu.")
async def shop(interaction: discord.Interaction):
    embed = discord.Embed(title="🛒 Tienda de Packs - Dibu", color=discord.Color.blurple())
    embed.add_field(name="📦 Mystery Dibu pack", value="7000 🔄\n`mystery`", inline=False)
    embed.add_field(name="📦 Dibu Prime pack", value="3500 🔄\n`prime`", inline=False)
    embed.add_field(name="📦 Dibu pack", value="1500 🔄\n`dibu`", inline=False)
    embed.add_field(name="📦 Dibu Supreme pack", value="40 🎟️\n`supreme`", inline=False)
    embed.add_field(name="📦 Dibu Deluxe pack", value="23 🎟️\n`deluxe`", inline=False)
    embed.add_field(name="📦 Basic pack", value="35 🎟️\n`basic`", inline=False)
    embed.add_field(name="📦 Premium pack", value="45 🎟️\n`premium`", inline=False)
    embed.add_field(name="📦 Exclusive pack", value="80 🎟️\n`exclusive`", inline=False)
    embed.add_field(name="📦 Ultimate pack", value="100 🎟️\n`ultimate`", inline=False)
    embed.add_field(name="📦 Legendary pack", value="120 🎟️\n`legendary`", inline=False)
    embed.set_footer(text="Usa /buy [pack] para comprar y guardar en tu mochila.")
    await interaction.response.send_message(embed=embed)

@client.tree.command(name="buy", description="Compra un pack de la tienda y guárdalo en tu mochila.")
@app_commands.describe(pack="Código del pack (ej: dibu, basic, supreme, ultimate, etc.)")
async def buy(interaction: discord.Interaction, pack: str):
    user_id_str = str(interaction.user.id)
    if user_id_str not in usuarios_datos:
        usuarios_datos[user_id_str] = {"dinero": 0, "tickets": 0}
    
    u_datos = usuarios_datos[user_id_str]
    pack = pack.lower().strip()

    costos = {
        'dibu': ('dinero', 1500),
        'mystery': ('dinero', 7000),
        'prime': ('dinero', 3500),
        'supreme': ('tickets', 40),
        'deluxe': ('tickets', 23),
        'basic': ('tickets', 35),
        'premium': ('tickets', 45),
        'exclusive': ('tickets', 80),
        'ultimate': ('tickets', 100),
        'legendary': ('tickets', 120)
    }

    if pack not in costos:
        await interaction.response.send_message("❌ Ese pack no existe. Revisa `/shop`.", ephemeral=True)
        return

    tipo_moneda, precio = costos[pack]
    if u_datos.get(tipo_moneda, 0) < precio:
        await interaction.response.send_message(f"❌ No tienes suficiente {'dinero 🔄' if tipo_moneda=='dinero' else 'tickets 🎟️'}. Necesitas {precio}.", ephemeral=True)
        return

    u_datos[tipo_moneda] -= precio
    if user_id_str not in inventario_packs: 
        inventario_packs[user_id_str] = []

    cod_pack = generar_codigo_pack(pack)
    nuevo_pack = {"tipo": pack, "codigo": cod_pack}

    inventario_packs[user_id_str].append(nuevo_pack)
    guardar_todo()

    embed = discord.Embed(
        title=f"📦 ¡Pack {pack.capitalize()} Comprado!", 
        description=f"El pack ha sido guardado en tu mochila.\n🔑 Código: `{cod_pack}`\nUsa `/inventario` para ver tu mochila o `/usar` para abrirlo.", 
        color=discord.Color.green()
    )
    await interaction.response.send_message(embed=embed, ephemeral=False)

vender_group = app_commands.Group(name="vender", description="Comandos de venta de cartas")

@vender_group.command(name="manualmente", description="Publica una carta en el mercado a un precio específico.")
@app_commands.describe(precio="Precio en dinero 🔄", codigo="Código único de tu carta")
async def vender_manualmente(interaction: discord.Interaction, precio: int, codigo: str):
    user_id_str = str(interaction.user.id)
    if user_id_str not in inventarios or not inventarios[user_id_str]:
        await interaction.response.send_message("❌ Tu inventario está vacío.", ephemeral=True)
        return

    if precio <= 0:
        await interaction.response.send_message("❌ El precio debe ser mayor a 0.", ephemeral=True)
        return

    carta_encontrada = None
    for carta in inventarios[user_id_str]:
        if carta.get("codigo").lower() == codigo.lower():
            carta_encontrada = carta
            break

    if not carta_encontrada:
        await interaction.response.send_message("❌ No posees ninguna carta con ese código en tu inventario.", ephemeral=True)
        return

    inventarios[user_id_str].remove(carta_encontrada)
    code_mercado = generar_codigo_mercado()

    marketplace_ofertas[code_mercado] = {
        "vendedor_id": user_id_str,
        "vendedor_nombre": interaction.user.name,
        "carta": carta_encontrada,
        "precio": precio
    }
    guardar_todo()

    embed = discord.Embed(title="🏷️ ¡Carta Publicada en el Mercado!", color=discord.Color.orange())
    embed.add_field(name="Carta", value=f"**{carta_encontrada['nombre']}** ({carta_encontrada['rareza']})", inline=False)
    embed.add_field(name="Precio", value=f"{precio} 🔄", inline=True)
    embed.add_field(name="Código de Compra", value=f"`{code_mercado}`", inline=True)
    embed.set_footer(text="Usa /comprar [código] para adquirirla.")
    
    await interaction.response.send_message(embed=embed, ephemeral=False)

@vender_group.command(name="automaticamente", description="Obtiene un precio estimado de venta según la rareza.")
@app_commands.describe(codigo="Código único de la carta a cotizar")
async def vender_automaticamente(interaction: discord.Interaction, codigo: str):
    user_id_str = str(interaction.user.id)
    if user_id_str not in inventarios or not inventarios[user_id_str]:
        await interaction.response.send_message("❌ Tu inventario está vacío.", ephemeral=True)
        return

    carta_encontrada = None
    for carta in inventarios[user_id_str]:
        if carta.get("codigo").lower() == codigo.lower():
            carta_encontrada = carta
            break

    if not carta_encontrada:
        await interaction.response.send_message("❌ No tienes ninguna carta con ese código.", ephemeral=True)
        return

    rareza = carta_encontrada.get("rareza")
    base = 750 if rareza == '1g' else (6500 if rareza == '2g' else 15000)
    precio_estimado = random.randint(int(base * 0.9), int(base * 1.1))

    embed = discord.Embed(title="📊 Cotización Automática", color=discord.Color.blue())
    embed.add_field(name="Carta", value=f"**{carta_encontrada['nombre']}** ({rareza})", inline=False)
    embed.add_field(name="Precio Estimado de Mercado", value=f"**{precio_estimado} 🔄**", inline=False)
    embed.set_footer(text=f"Puedes usar /vender manualmente precio:{precio_estimado} codigo:{codigo}")
    
    await interaction.response.send_message(embed=embed, ephemeral=True)

client.tree.add_command(vender_group)

@client.tree.command(name="mercado", description="Abre el mercado y verifica lo que está a la venta.")
@app_commands.choices(tipo=[
    app_commands.Choice(name="Deportistas", value="deportistas"),
    app_commands.Choice(name="Objetos", value="objetos")
])
@app_commands.describe(
    tipo="Filtrar por tipo (deportistas o objetos)",
    seleccion="Selección general o categoría",
    deportista="Nombre del deportista",
    rareza="Rareza de la carta (1g, 2g, 3g)",
    era="Era de la carta",
    equipo="Equipo del deportista",
    vendedor="Usuario vendedor de la oferta"
)
async def mercado(
    interaction: discord.Interaction, 
    tipo: app_commands.Choice[str] = None, 
    seleccion: str = None, 
    deportista: str = None, 
    rareza: str = None, 
    era: str = None, 
    equipo: str = None, 
    vendedor: discord.User = None
):
    if not marketplace_ofertas:
        await interaction.response.send_message("🛒 El mercado está vacío actualmente. ¡Usa `/vender manualmente` para publicar algo!", ephemeral=True)
        return

    ofertas_filtradas = list(marketplace_ofertas.items())

    if rareza:
        ofertas_filtradas = [o for o in ofertas_filtradas if o[1]['carta']['rareza'].lower() == rareza.lower().strip()]
    if vendedor:
        ofertas_filtradas = [o for o in ofertas_filtradas if o[1]['vendedor_id'] == str(vendedor.id)]
    if deportista:
        ofertas_filtradas = [o for o in ofertas_filtradas if deportista.lower() in o[1]['carta']['nombre'].lower()]

    if vendedor and not ofertas_filtradas:
        vendedor_nombre = vendedor.name if hasattr(vendedor, 'name') else "El usuario"
        await interaction.response.send_message(f"ℹ️ El usuario **{vendedor_nombre}** no tiene ningún producto a la venta en este momento.", ephemeral=True)
        return

    if not ofertas_filtradas:
        await interaction.response.send_message("❌ No se encontraron ofertas que coincidan con los filtros aplicados.", ephemeral=True)
        return

    embed = discord.Embed(title="🛒 Mercado de Coleccionistas", color=discord.Color.gold())
    
    descripcion = ""
    for cod_mercado, oferta in ofertas_filtradas[:10]:
        carta = oferta["carta"]
        estrellas = "⭐" if carta['rareza'] == '1g' else ("⭐⭐" if carta['rareza'] == '2g' else "⭐⭐⭐")
        descripcion += f"**{carta['nombre']}** {estrellas} (Copia #{carta['copia']})\n" \
                       f"💰 Precio: **{oferta['precio']} 🔄** | Vendedor: {oferta['vendedor_nombre']}\n" \
                       f"🔑 Código de compra: `{cod_mercado}`\n\n"

    embed.description = descripcion
    total_paginas = max(1, (len(ofertas_filtradas) + 9) // 10)
    embed.set_footer(text=f"Página 1/{total_paginas}  •  Usa /comprar [código] para adquirir una carta.")
    
    await interaction.response.send_message(embed=embed, ephemeral=False)

@client.tree.command(name="comprar", description="Compra una carta publicada en el mercado (incluye recuperar la tuya si te arrepientes).")
@app_commands.describe(codigo="Código de la oferta del mercado")
async def comprar(interaction: discord.Interaction, codigo: str):
    user_id_str = str(interaction.user.id)
    codigo = codigo.upper().strip()

    if codigo not in marketplace_ofertas:
        await interaction.response.send_message("❌ No existe ninguna oferta activa con ese código en el mercado.", ephemeral=True)
        return

    oferta = marketplace_ofertas[codigo]
    vendedor_id = oferta["vendedor_id"]
    precio = oferta["precio"]
    carta = oferta["carta"]

    if user_id_str not in usuarios_datos:
        usuarios_datos[user_id_str] = {"dinero": 0, "tickets": 0}

    comprador_datos = usuarios_datos[user_id_str]

    if user_id_str == vendedor_id:
        if user_id_str not in inventarios: inventarios[user_id_str] = []
        inventarios[user_id_str].append(carta)
        del marketplace_ofertas[codigo]
        guardar_todo()

        embed = discord.Embed(title="🔄 ¡Retirada de Carta del Mercado!", color=discord.Color.blue())
        embed.description = f"Te arrepentiste de la venta, así que recuperaste tu carta **{carta['nombre']}** ({carta['rareza']}) de vuelta a tu inventario."
        await interaction.response.send_message(embed=embed, ephemeral=False)
        return

    if comprador_datos.get("dinero", 0) < precio:
        await interaction.response.send_message(f"❌ No tienes suficiente dinero. Necesitas **{precio} 🔄**.", ephemeral=True)
        return

    comprador_datos["dinero"] -= precio
    
    if vendedor_id not in usuarios_datos:
        usuarios_datos[vendedor_id] = {"dinero": 0, "tickets": 0}
    usuarios_datos[vendedor_id]["dinero"] += precio

    if user_id_str not in inventarios: inventarios[user_id_str] = []
    inventarios[user_id_str].append(carta)

    del marketplace_ofertas[codigo]
    guardar_todo()

    embed = discord.Embed(title="✅ ¡Compra Exitosa en el Mercado!", color=discord.Color.green())
    embed.add_field(name="Carta Adquirida", value=f"**{carta['nombre']}** ({carta['rareza']})", inline=False)
    embed.add_field(name="Costo", value=f"{precio} 🔄 pagados al vendedor", inline=False)
    
    await interaction.response.send_message(embed=embed, ephemeral=False)

perfil_group = app_commands.Group(name="perfil", description="Comandos de perfil de usuario")

@perfil_group.command(name="visualizar", description="Muestra las estadísticas y perfil de un coleccionista.")
@app_commands.describe(usuario="El usuario cuyo perfil deseas ver (opcional)")
async def perfil_visualizar(interaction: discord.Interaction, usuario: discord.User = None):
    objetivo = usuario if usuario else interaction.user
    user_id_str = str(objetivo.id)

    if user_id_str not in usuarios_datos:
        usuarios_datos[user_id_str] = {"fecha_inicio": datetime.now().strftime("%d/%m/%Y"), "dinero": 0, "tickets": 0, "racha": 1}
        guardar_todo()

    datos = usuarios_datos[user_id_str]
    total_cartas = len(inventarios.get(user_id_str, []))

    embed = discord.Embed(title=f"Perfil de {objetivo.name}", color=discord.Color.dark_embed())
    embed.add_field(name="Empezó a jugar ⏳", value=datos.get("fecha_inicio", "Desconocido"), inline=False)
    embed.add_field(name="Dinero 🔄", value=str(datos.get("dinero", 0)), inline=False)
    embed.add_field(name="Tickets 🎟️", value=str(datos.get("tickets", 0)), inline=False)
    embed.add_field(name="Cartas 🎒", value=str(total_cartas), inline=False)
    embed.add_field(name="Racha 🔁", value=str(datos.get("racha", 1)), inline=False)

    await interaction.response.send_message(embed=embed, ephemeral=False)

client.tree.add_command(perfil_group)

@client.event
async def on_ready():
    print(f'¡Conectado como {client.user}! Búsqueda interactiva en inventario y reglas de Emiliano Martínez (Selección Argentina) aplicadas.')

client.run(TOKEN)