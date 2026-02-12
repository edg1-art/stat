import os
import discord
from discord.ext import commands
import sqlite3
import datetime
from datetime import datetime, timedelta
import asyncio
from dotenv import load_dotenv
from discord import app_commands

load_dotenv()

class StatsBot(commands.Bot):
    def __init__(self):
        intents = discord.Intents.default()
        intents.messages = True
        intents.message_content = True
        intents.guilds = True
        intents.voice_states = True
        intents.members = True
        
        super().__init__(
            command_prefix="!",
            intents=intents,
            help_command=None
        )
        
        self.db_conn = None
        self.voice_sessions = {}  # {user_id: {channel_id: join_time}}

    async def setup_hook(self):
        self.init_database()
        await self.tree.sync()
        print("Бот успешно запущен!")

    def init_database(self):
        self.db_conn = sqlite3.connect('stats.db')
        cursor = self.db_conn.cursor()
        
        # Таблица для сообщений
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                guild_id INTEGER NOT NULL,
                channel_id INTEGER NOT NULL,
                message_count INTEGER DEFAULT 1,
                date DATE NOT NULL,
                UNIQUE(user_id, guild_id, channel_id, date)
            )
        ''')
        
        # Таблица для голосового времени
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS voice_time (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                guild_id INTEGER NOT NULL,
                channel_id INTEGER NOT NULL,
                minutes INTEGER NOT NULL,
                date DATE NOT NULL,
                UNIQUE(user_id, guild_id, channel_id, date)
            )
        ''')
        
        self.db_conn.commit()

    async def on_ready(self):
        print(f'Бот {self.user} подключен к Discord!')
        print(f'Серверы: {len(self.guilds)}')

    async def on_message(self, message):
        if message.author.bot:
            return
            
        # Записываем сообщение в статистику
        await self.record_message(message)
        
        # Обрабатываем команды
        await self.process_commands(message)

    async def record_message(self, message):
        cursor = self.db_conn.cursor()
        today = datetime.now().date()
        
        cursor.execute('''
            INSERT OR REPLACE INTO messages 
            (user_id, guild_id, channel_id, message_count, date)
            VALUES (?, ?, ?, 
                COALESCE((SELECT message_count FROM messages 
                         WHERE user_id=? AND guild_id=? AND channel_id=? AND date=?), 0) + 1, 
                ?)
        ''', (message.author.id, message.guild.id, message.channel.id,
              message.author.id, message.guild.id, message.channel.id, today,
              today))
        
        self.db_conn.commit()

    async def on_voice_state_update(self, member, before, after):
        # Пользователь присоединился к голосовому каналу
        if before.channel is None and after.channel is not None:
            if member.id not in self.voice_sessions:
                self.voice_sessions[member.id] = {}
            self.voice_sessions[member.id][after.channel.id] = datetime.now()
            
        # Пользователь вышел из голосового канала
        elif before.channel is not None and after.channel is None:
            if member.id in self.voice_sessions and before.channel.id in self.voice_sessions[member.id]:
                join_time = self.voice_sessions[member.id][before.channel.id]
                duration = datetime.now() - join_time
                minutes = int(duration.total_seconds() / 60)
                
                if minutes > 0:
                    await self.record_voice_time(member, before.channel, minutes)
                
                del self.voice_sessions[member.id][before.channel.id]
                if not self.voice_sessions[member.id]:
                    del self.voice_sessions[member.id]
                    
        # Пользователь перешел между каналами
        elif before.channel is not None and after.channel is not None and before.channel.id != after.channel.id:
            # Записываем время в старом канале
            if member.id in self.voice_sessions and before.channel.id in self.voice_sessions[member.id]:
                join_time = self.voice_sessions[member.id][before.channel.id]
                duration = datetime.now() - join_time
                minutes = int(duration.total_seconds() / 60)
                
                if minutes > 0:
                    await self.record_voice_time(member, before.channel, minutes)
                
                del self.voice_sessions[member.id][before.channel.id]
            
            # Начинаем отслеживать в новом канале
            if member.id not in self.voice_sessions:
                self.voice_sessions[member.id] = {}
            self.voice_sessions[member.id][after.channel.id] = datetime.now()

    async def record_voice_time(self, member, channel, minutes):
        cursor = self.db_conn.cursor()
        today = datetime.now().date()
        
        cursor.execute('''
            INSERT OR REPLACE INTO voice_time 
            (user_id, guild_id, channel_id, minutes, date)
            VALUES (?, ?, ?, 
                COALESCE((SELECT minutes FROM voice_time 
                         WHERE user_id=? AND guild_id=? AND channel_id=? AND date=?), 0) + ?, 
                ?)
        ''', (member.id, member.guild.id, channel.id,
              member.id, member.guild.id, channel.id, today, minutes,
              today))
        
        self.db_conn.commit()

bot = StatsBot()

def parse_date(date_str: str) -> datetime.date:
    """Парсит дату в формате ДД.ММ.ГГ или ДД.ММ.ГГГГ"""
    try:
        date_str = date_str.replace('.', '-').replace('/', '-')
        parts = date_str.split('-')
        
        if len(parts) == 3:
            day, month = int(parts[0]), int(parts[1])
            year = int(parts[2])
            
            # Добавляем 2000 для годов в формате ГГ
            if year < 100:
                year += 2000
                
            return datetime(year, month, day).date()
    except:
        pass
    return None

@bot.tree.command(name="stat", description="Показать статистику пользователей")
@app_commands.describe(
    start_date="Начальная дата в формате ДД.ММ.ГГ (например: 01.01.26)",
    role="Фильтр по роли (оставьте пустым для всех пользователей)"
)
async def stat_slash(
    interaction: discord.Interaction, 
    start_date: str = None,
    role: discord.Role = None
):
    """Показать статистику с указанной даты по сегодняшний день"""
    await interaction.response.defer()
    
    if start_date:
        start = parse_date(start_date)
        if not start:
            await interaction.followup.send("❌ Неверный формат даты! Используйте ДД.ММ.ГГ")
            return
    else:
        start = datetime.now().date() - timedelta(days=7)
    
    end = datetime.now().date()
    
    cursor = bot.db_conn.cursor()
    
    # Базовый запрос для сообщений
    msg_query = '''
        SELECT user_id, SUM(message_count) as total_messages, COUNT(DISTINCT channel_id) as channels
        FROM messages 
        WHERE guild_id=? AND date BETWEEN ? AND ?
    '''
    msg_params = [interaction.guild.id, start, end]
    
    # Базовый запрос для голосового времени
    voice_query = '''
        SELECT user_id, SUM(minutes) as total_minutes, COUNT(DISTINCT channel_id) as channels
        FROM voice_time 
        WHERE guild_id=? AND date BETWEEN ? AND ?
    '''
    voice_params = [interaction.guild.id, start, end]
    
    # Добавляем фильтр по роли если указана
    if role:
        member_ids = [member.id for member in role.members]
        if member_ids:
            msg_query += f' AND user_id IN ({",".join(["?"]*len(member_ids))})'
            msg_params.extend(member_ids)
            
            voice_query += f' AND user_id IN ({",".join(["?"]*len(member_ids))})'
            voice_params.extend(member_ids)
    
    msg_query += ' GROUP BY user_id ORDER BY total_messages DESC LIMIT 20'
    voice_query += ' GROUP BY user_id ORDER BY total_minutes DESC LIMIT 20'
    
    cursor.execute(msg_query, msg_params)
    msg_results = cursor.fetchall()
    
    cursor.execute(voice_query, voice_params)
    voice_results = cursor.fetchall()
    
    # Формируем описание периода
    if start == end:
        period_desc = f"за {start.strftime('%d.%m.%y')}"
    else:
        days_diff = (end - start).days
        if days_diff == 7:
            period_desc = "за последние 7 дней"
        else:
            period_desc = f"с {start.strftime('%d.%m.%y')} по {end.strftime('%d.%m.%y')}"
    
    if role:
        period_desc += f" (роль: {role.name})"
    
    embed = discord.Embed(
        title=f"📊 Статистика пользователей",
        color=discord.Color.blue(),
        description=period_desc
    )
    
    # Топ по сообщениям
    msg_text = ""
    for i, (user_id, count, channels) in enumerate(msg_results[:10], 1):
        user = interaction.guild.get_member(user_id)
        if user:
            msg_text += f"**{i}.** {user.display_name} - **{count}** сообщений\n"
    
    if msg_text:
        embed.add_field(name="💬 Топ по сообщениям", value=msg_text, inline=False)
    
    # Топ по голосовому времени
    voice_text = ""
    for i, (user_id, minutes, channels) in enumerate(voice_results[:10], 1):
        user = interaction.guild.get_member(user_id)
        if user:
            hours = minutes // 60
            mins = minutes % 60
            voice_text += f"**{i}.** {user.display_name} - **{hours}ч {mins}м**\n"
    
    if voice_text:
        embed.add_field(name="🎤 Топ по голосовому времени", value=voice_text, inline=False)
    
    if not msg_text and not voice_text:
        embed.description = f"Нет данных за указанный период {period_desc}"
    
    embed.set_footer(text=f"Запрошено: {interaction.user.display_name}")
    
    await interaction.followup.send(embed=embed)

@bot.tree.command(name="stat_top", description="Показать топ активных пользователей")
@app_commands.describe(
    days="Количество дней (по умолчанию: 7)",
    limit="Количество пользователей в топе (по умолчанию: 5)",
    role="Фильтр по роли (оставьте пустым для всех пользователей)"
)
async def stat_top_slash(
    interaction: discord.Interaction,
    days: int = 7,
    limit: int = 5,
    role: discord.Role = None
):
    """Показать топ пользователей за указанное количество дней"""
    await interaction.response.defer()
    
    end_date = datetime.now().date()
    start_date = end_date - timedelta(days=days)
    
    cursor = bot.db_conn.cursor()
    
    # Базовый запрос для сообщений
    msg_query = '''
        SELECT user_id, SUM(message_count) as total_messages
        FROM messages 
        WHERE guild_id=? AND date BETWEEN ? AND ?
    '''
    msg_params = [interaction.guild.id, start_date, end_date]
    
    # Базовый запрос для голосового времени
    voice_query = '''
        SELECT user_id, SUM(minutes) as total_minutes
        FROM voice_time 
        WHERE guild_id=? AND date BETWEEN ? AND ?
    '''
    voice_params = [interaction.guild.id, start_date, end_date]
    
    # Добавляем фильтр по роли если указана
    if role:
        member_ids = [member.id for member in role.members]
        if member_ids:
            msg_query += f' AND user_id IN ({",".join(["?"]*len(member_ids))})'
            msg_params.extend(member_ids)
            
            voice_query += f' AND user_id IN ({",".join(["?"]*len(member_ids))})'
            voice_params.extend(member_ids)
    
    msg_query += ' GROUP BY user_id ORDER BY total_messages DESC LIMIT ?'
    voice_query += ' GROUP BY user_id ORDER BY total_minutes DESC LIMIT ?'
    
    msg_params.append(limit)
    voice_params.append(limit)
    
    cursor.execute(msg_query, msg_params)
    msg_top = cursor.fetchall()
    
    cursor.execute(voice_query, voice_params)
    voice_top = cursor.fetchall()
    
    period_desc = f"за последние {days} дней"
    if role:
        period_desc += f" (роль: {role.name})"
    
    embed = discord.Embed(
        title=f"🏆 Топ активных пользователей",
        color=discord.Color.gold(),
        description=period_desc
    )
    
    # Формируем топ по сообщениям
    msg_text = ""
    for i, (user_id, count) in enumerate(msg_top, 1):
        user = interaction.guild.get_member(user_id)
        if user:
            msg_text += f"**{i}.** {user.display_name} - **{count}** сообщений\n"
    
    if msg_text:
        embed.add_field(name="💬 Топ по сообщениям", value=msg_text, inline=False)
    
    # Формируем топ по голосовому времени
    voice_text = ""
    for i, (user_id, minutes) in enumerate(voice_top, 1):
        user = interaction.guild.get_member(user_id)
        if user:
            hours = minutes // 60
            mins = minutes % 60
            voice_text += f"**{i}.** {user.display_name} - **{hours}ч {mins}м**\n"
    
    if voice_text:
        embed.add_field(name="🎤 Топ по голосовому времени", value=voice_text, inline=False)
    
    if not msg_text and not voice_text:
        embed.description = f"Нет данных за указанный период {period_desc}"
    
    embed.set_footer(text=f"Запрошено: {interaction.user.display_name}")
    
    await interaction.followup.send(embed=embed)

@bot.tree.command(name="backup", description="Сохранить статистику в файл")
@app_commands.describe(
    format="Формат файла (json или csv)"
)
async def backup_slash(interaction: discord.Interaction, format: str = "json"):
    """Экспортировать всю статистику в файл"""
    await interaction.response.defer()
    
    cursor = bot.db_conn.cursor()
    
    # Получаем все данные
    cursor.execute('SELECT * FROM messages ORDER BY date DESC')
    messages_data = cursor.fetchall()
    
    cursor.execute('SELECT * FROM voice_time ORDER BY date DESC')
    voice_data = cursor.fetchall()
    
    if format.lower() == "json":
        import json
        
        backup_data = {
            "messages": [
                {
                    "user_id": row[1],
                    "guild_id": row[2], 
                    "channel_id": row[3],
                    "message_count": row[4],
                    "date": row[5]
                } for row in messages_data
            ],
            "voice_time": [
                {
                    "user_id": row[1],
                    "guild_id": row[2],
                    "channel_id": row[3], 
                    "minutes": row[4],
                    "date": row[5]
                } for row in voice_data
            ],
            "backup_date": datetime.now().isoformat()
        }
        
        filename = f"stats_backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        
        # Создаем файл
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(backup_data, f, ensure_ascii=False, indent=2)
            
    else:  # CSV
        import csv
        
        filename = f"stats_backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        
        with open(filename, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow(['Type', 'User ID', 'Guild ID', 'Channel ID', 'Value', 'Date'])
            
            for row in messages_data:
                writer.writerow(['message', row[1], row[2], row[3], row[4], row[5]])
                
            for row in voice_data:
                writer.writerow(['voice', row[1], row[2], row[3], row[4], row[5]])
    
    # Отправляем файл
    await interaction.followup.send(
        f"📁 Бэкап статистики создан: {filename}",
        file=discord.File(filename)
    )
    
    # Удаляем временный файл
    import os
    os.remove(filename)

@bot.tree.command(name="restore", description="Восстановить статистику из файла")
async def restore_slash(interaction: discord.Interaction, attachment: discord.Attachment):
    """Восстановить статистику из бэкапа"""
    await interaction.response.defer()
    
    if not attachment.filename.endswith(('.json', '.csv')):
        await interaction.followup.send("❌ Неверный формат файла! Используйте .json или .csv")
        return
    
    # Скачиваем файл
    import os
    
    await attachment.save(attachment.filename)
    
    cursor = bot.db_conn.cursor()
    restored_messages = 0
    restored_voice = 0
    
    try:
        if attachment.filename.endswith('.json'):
            import json
            
            with open(attachment.filename, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            # Восстанавливаем сообщения
            for msg in data.get('messages', []):
                cursor.execute('''
                    INSERT OR REPLACE INTO messages 
                    (user_id, guild_id, channel_id, message_count, date)
                    VALUES (?, ?, ?, ?, ?)
                ''', (msg['user_id'], msg['guild_id'], msg['channel_id'], 
                      msg['message_count'], msg['date']))
                restored_messages += 1
            
            # Восстанавливаем голосовое время
            for voice in data.get('voice_time', []):
                cursor.execute('''
                    INSERT OR REPLACE INTO voice_time 
                    (user_id, guild_id, channel_id, minutes, date)
                    VALUES (?, ?, ?, ?, ?)
                ''', (voice['user_id'], voice['guild_id'], voice['channel_id'],
                      voice['minutes'], voice['date']))
                restored_voice += 1
                
        else:  # CSV
            import csv
            
            with open(attachment.filename, 'r', encoding='utf-8') as f:
                reader = csv.reader(f)
                next(reader)  # Пропускаем заголовок
                
                for row in reader:
                    if row[0] == 'message':
                        cursor.execute('''
                            INSERT OR REPLACE INTO messages 
                            (user_id, guild_id, channel_id, message_count, date)
                            VALUES (?, ?, ?, ?, ?)
                        ''', (int(row[1]), int(row[2]), int(row[3]), int(row[4]), row[5]))
                        restored_messages += 1
                    elif row[0] == 'voice':
                        cursor.execute('''
                            INSERT OR REPLACE INTO voice_time 
                            (user_id, guild_id, channel_id, minutes, date)
                            VALUES (?, ?, ?, ?, ?)
                        ''', (int(row[1]), int(row[2]), int(row[3]), int(row[4]), row[5]))
                        restored_voice += 1
        
        bot.db_conn.commit()
        
        embed = discord.Embed(
            title="✅ Статистика восстановлена",
            color=discord.Color.green(),
            description=f"Восстановлено записей:\n"
                       f"💬 Сообщения: {restored_messages}\n"
                       f"🎤 Голосовое время: {restored_voice}"
        )
        
        await interaction.followup.send(embed=embed)
        
    except Exception as e:
        await interaction.followup.send(f"❌ Ошибка восстановления: {str(e)}")
    
    finally:
        # Удаляем временный файл
        os.remove(attachment.filename)

@bot.tree.command(name="info", description="Информация о боте")
async def info_slash(interaction: discord.Interaction):
    """Информация о боте"""
    cursor = bot.db_conn.cursor()
    
    # Получаем общую статистику
    cursor.execute('SELECT COUNT(*), SUM(message_count) FROM messages')
    msg_stats = cursor.fetchone()
    
    cursor.execute('SELECT COUNT(*), SUM(minutes) FROM voice_time')
    voice_stats = cursor.fetchone()
    
    embed = discord.Embed(
        title="📊 Discord Stats Bot",
        color=discord.Color.green(),
        description="Бот для сбора статистики пользователей Discord"
    )
    
    embed.add_field(name="🔧 Команды", value=
        "`/stat` - статистика пользователей с указанной даты\n"
        "`/stat_top` - топ активных пользователей\n"
        "`/backup` - сохранить статистику в файл\n"
        "`/restore` - восстановить статистику из файла\n"
        "`/info` - информация о боте", inline=False)
    
    embed.add_field(name="📈 Общая статистика", value=
        f"💬 Всего сообщений: {msg_stats[1] or 0}\n"
        f"🎤 Всего минут в голосовых: {voice_stats[1] or 0}\n"
        f"👥 Уникальных пользователей: {msg_stats[0] or 0}", inline=False)
    
    embed.add_field(name="⚙️ Что отслеживается", value=
        "• Количество сообщений по каналам\n"
        "• Время в голосовых каналах\n"
        "• Статистика за любой период\n"
        "• Фильтрация по ролям\n"
        "• Бэкап и восстановление данных", inline=False)
    
    embed.add_field(name="📅 Формат даты", value=
        "ДД.ММ.ГГ (например: 01.01.26)\n"
        "ДД.ММ.ГГГГ (например: 01.01.2026)", inline=False)
    
    embed.set_footer(text="Создан для bothost.ru | Поддержка бэкапа статистики")
    
    await interaction.response.send_message(embed=embed)

if __name__ == "__main__":
    token = os.getenv("DISCORD_BOT_TOKEN")
    if not token:
        print("Ошибка: DISCORD_BOT_TOKEN не найден в переменных окружения!")
        print("Добавьте токен в .env файл или переменные окружения")
    else:
        bot.run(token)
