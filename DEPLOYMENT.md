# 🚀 Развертывание на bothost.ru

## 📋 Пошаговая инструкция

### 1. Создание Discord бота и получение токена

1. Перейдите на [Discord Developer Portal](https://discord.com/developers/applications)
2. Нажмите **"New Application"** → введите название (например: "Stats Bot")
3. Перейдите во вкладку **"Bot"** → нажмите **"Add Bot"**
4. Скопируйте **BOT TOKEN** (это и есть ваш токен!)
5. Включите **Message Content Intent** и **Server Members Intent**
6. Перейдите во вкладку **"OAuth2" → "URL Generator"**
7. Выберите scopes: `bot`, `applications.commands`
8. Выберите permissions: `Administrator`
9. Скопируйте сгенерированную ссылку и добавьте бота на сервер

### 2. Загрузка на GitHub

1. Создайте новый репозиторий на [GitHub](https://github.com/new)
2. Название: `discord-stats-bot`
3. Сделайте его публичным
4. Выполните в терминале:
```bash
cd C:\Users\berse\CascadeProjects\discord-stats-bot
git init
git add .
git commit -m "Initial commit"
git remote add origin https://github.com/ВАШ_НИК/discord-stats-bot.git
git push -u origin main
```

### 3. Настройка на bothost.ru

1. Перейдите в [личный кабинет bothost.ru](https://bothost.ru)
2. Нажмите **"Добавить бота"**
3. **Git URL репозитория**: `https://github.com/ВАШ_НИК/discord-stats-bot.git`
4. **Ветка**: `main`
5. **Главный файл**: `main.py`
6. **Переменные окружения**:
   - `DISCORD_BOT_TOKEN`: ваш_токен_здесь

### 4. Запуск

1. Нажмите **"Сохранить и запустить"**
2. Дождитесь развертывания (обычно 1-2 минуты)
3. Бот появится онлайн на вашем сервере

## 🔧 Важные настройки

### Права бота в Discord:
- Administrator (для доступа к статистике)
- Read Messages/View Channels
- Send Messages
- Embed Links
- Connect/Speak (для отслеживания голосовых каналов)

### Переменные окружения:
```
DISCORD_BOT_TOKEN=ваш_токен_от_discord_developer_portal
```

## ✅ Проверка работы

После запуска проверьте команды:
- `/info` - информация о боте
- `/stat` - статистика за последние 7 дней
- `/stat_top` - топ активных пользователей

## 🐛 Если что-то не работает

1. Проверьте токен в переменных окружения
2. Убедитесь что бот имеет права администратора
3. Проверьте логи в панели bothost.ru
4. Убедитесь что включены Message Content Intent в настройках бота Discord
