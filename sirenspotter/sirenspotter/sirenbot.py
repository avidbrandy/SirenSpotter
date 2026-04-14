from sirenspotter.models import Alert, Incident, Location, Message, Station, Unit, User
from sirenspotter.settings import bot_token, map_api

from telegram import Update
from telegram.constants import ChatType
from telegram.ext import ApplicationBuilder, ContextTypes, CommandHandler

#from telegram.ext import filters, Updater, CommandHandler, CallbackContext, MessageHandler

from datetime import datetime
from pytz import timezone

import asyncio
import json
import logging
import os
import re
import requests


os.environ["DJANGO_ALLOW_ASYNC_UNSAFE"] = "true"

logging.basicConfig(filename='logs/sirenbot.log', filemode='a', level=logging.INFO, 
                    format="%(asctime)s %(levelname)-2s %(message)s")


async def addsiren(update: Update, context: ContextTypes.DEFAULT_TYPE):

    process_update(update)

    logger = logging.getLogger("addsiren")

    user = User.objects.get(_id=update.message.chat.id)
    alerts = Alert.objects.filter(user=user, active=True)
    duplicate = False

    # checks that there's at least a number in the string. otherwise not an address
    number = False
    for c in update.message.text:
        if c.isdecimal():
            number = True

    for alert in alerts:
        if alert.location.address in update.message.text:
            duplicate = True
            break
    address = strip_command('/addsiren', update.message.text)
    if duplicate:
        await update.message.reply_text(f'You already have a siren set up for {alert.location.address}')
    elif profanity(update.message.text):
        await update.message.reply_text('That sounds like a dirty address')
    elif alerts.count() >= 10:
        await update.message.reply_text('You have 10 of 10 sirens enabled. Please remove one first before adding another.')
    elif not strip_command('/addsiren', update.message.text):
        await update.message.reply_text('Add a siren by typing an andress like \"/addsiren 600 4th Ave\"')
    elif len(update.message.text) < 15:
        await update.message.reply_text(f'But where exactly is "{address}"?')
    elif len(address.split(' ')) == 1: # or not number 
        await update.message.reply_text('Are you sure that\'s an address?')
    else:
        try:
            url = 'https://maps.googleapis.com/maps/api/geocode/json' 
            db_location = Location.objects.filter(address__contains=address.split(' ')[0])
            
            location = False
            if db_location:
                for l in db_location:
                    if address.lower() in l.address.lower():
                        location = l
                        break
            if location:
                pass
            # try to find in database by street_number and name
            elif address.split()[0].isdecimal():
                street_number_check = Location.objects.filter(street_number=int(address.split()[0]))
                if street_number_check:
                    if len(address.split()) > 1:
                        for l in street_number_check:
                            if address.split()[1].lower() in l.street_name.lower():
                                location = l
                                break
            if location:
                pass
            else:
                if 'seattle' not in address.lower():
                    address += ', Seattle'
                params = {'sensor': 'false', 'address': address, 'key': geolocation_api}
                try:
                    response = requests.get(url, params=params)
                except:
                    time.sleep(3)
                    response = requests.get(url, params=params)
                if response.status_code == 200:
                    data = json.loads(response.content)['results'][0]
                    latitude = data['geometry']['location']['lat']
                    longitude = data['geometry']['location']['lng']
                    address = data['formatted_address']
                    location = Location(address=address, latitude=latitude, longitude=longitude)

                    if 'plus_code' in data.keys():
                        if 'global_code' in data['plus_code'].keys():
                            location.global_code =data['plus_code']['global_code']
                    if 'place_id' in data.keys():
                            location.place_id = data['place_id']

                    for piece in data['address_components']:

                        _type = piece['types'][0]
                        if _type == 'street_number':    
                            location.street_number = piece['short_name']
                        elif _type == 'route':
                            location.street_name = piece['short_name']
                        elif _type == 'locality':
                            location.city = piece['short_name']
                        elif _type == 'administrative_area_level_1':
                            location.county = piece['short_name']
                        elif _type == 'country':
                            location.country = piece['short_name']
                        elif _type == 'postal_code':
                            location.postal_code = piece['short_name']

                location.save()

            # check for duplicates in database
            for _a in alerts:
                if _a.location.street_number == location.street_number and _a.location.street_name == location.street_name:
                    await update.message.reply_text(f'I\'m showing you already have this siren.\n\
\n\
If this is incorrect, type /report')
                    duplicate = True
                    break
            if not duplicate:
                alert = Alert(_id=f'{user._id}-{location.address}', location=location, user=user)
                alert.save()

                await update.message.reply_text(f'Added siren for:\n\
\n\
{location.address}.\n\
\n\
You have {alerts.count()+1} sirens enabled')
                await update.message.reply_location(latitude=location.latitude, longitude=location.longitude)
                logger.info(f"{user._id} : Added Alert : {location.address}")
        except:
            logger.error("Unknown Error")
            await update.message.reply_text('There was an error. click /report to let David know.')


def add_user(update):

    logger = logging.getLogger("add_user")

    # (update) can be Dict, Update object, or list of Update objects
    if type(update) == list:
        for u in update:
            add_user(u)
        return

    # adds TG users to the database if they don't already exist
    # list is for chatrooms adding multiple members at once
    new_users = []

    # Message
    if update.message.text:
        new_user = update.message.from_user
        new_users.append(new_user)

    # New Chatroom User
    if update.message.new_chat_members:
        for new_user in update.message.new_chat_members:
            new_users.append(new_user)

    for new_user in new_users:

        user = User(_id = new_user.id)
        
        if new_user.username:
            try:
                user.username = new_user.username
            except:
                pass
        if new_user.first_name:
            user.first_name = new_user.first_name
        if new_user.last_name:
            user.last_name = new_user.last_name

        user.save()
        if user.username:
            logger.info(f'Added user {user._id} - {user.username}')
        elif user.first_name:
            if user.last_name:
                logger.info(f'Added user {user._id} - {user.first_name} {user.last_name}')
            else:
                logger.info(f'Added user {user._id} - {user.first_name}')
    return


async def catchall(update: Update, context: ContextTypes.DEFAULT_TYPE):

    logger = logging.getLogger("catchall")

    process_update(update)
    if update.effective_chat.type.name == "PRIVATE":

        if profanity(update.message.text):
            await update.message.reply_text('Such dirty language to use against a simple bot.')
        elif compliments(update.message.text):
            await update.message.reply_text(f'No you\'re {word}!')
        elif 'who am i' in update.message.text.lower() or 'who are you' in update.message.text.lower():
            await update.message.reply_text('Who am we, really? I prefer to leave that up to the observer, because I will never finish answering that.')
        elif update.message.text == 'test':
            await update.message.reply_text('I\'m working just fine.')
        elif update.message.text == 'ping':
            await update.message.reply_text('pong')
        elif 'love' in update.message.text:
            await update.message.reply_text('Bots do not understand the concept of love.')
        else:
            await update.message.reply_text('I am but a simple bot.\n\n\
Perhaps try the /help command?')


def compliments(text):

    compliments = ['awesome', 'cool', 'sweet', 'amazing']
    for word in compliments:
        if word in text.lower():
            return True
    return False


async def feedback(update: Update, context: ContextTypes.DEFAULT_TYPE):

    logger = logging.getLogger("feedback")

    # send feedback messages
    process_update(update)
    if update.effective_chat.type.name == "PRIVATE":
        if update.message.text == '/report':
            await update.message.reply_text('Thanks for reporting a bug. David will check it out')
        elif update.message.text == '/feedback':
            await update.message.reply_text('Please type /feedback followed by your message')
        elif len(update.message.text) < 20:
            await update.message.reply_text('Was that something? Try again.')
        elif profanity(update.message.text):
            if 'ur mom' in update.message.text.lower():
                await update.message.reply_text('My mother was an air raid siren. She died a hero.')
            else:
                await update.message.reply_text('Is this feedback meant to help or hurt?')
        else:
            await update.message.reply_text('Thanks, I\'ll let David know!')


async def helpmenu(update: Update, context: ContextTypes.DEFAULT_TYPE):

    logger = logging.getLogger("helpmenu")

    # lists all available bot commands for the User
    process_update(update)
    if update.effective_chat.type.name == "PRIVATE":
        await update.message.reply_text('Here is my list of commands:\n\
\n\
/help - Brings up this menu.\n\
\n\
/sirens- Add/remove private alerts for any address in Seattle. \
if the Fire Department sends a vehicle, you\'ll be privately notified the moment it happens.\n\
\n\
/feedback - Start any message with /feedback to tell David about new features you want made or broken things you want fixed.\n')

# /stats - See graphs and statistics related to Seattle Fire Department
# \n\
#/search - Search Seattle Fire Department incidents for whatever the hell you\'re looking for.\n\


async def mysirens(update: Update, context: ContextTypes.DEFAULT_TYPE):

    logger = logging.getLogger("mysirens")

    process_update(update)
    alerts = Alert.objects.filter(user=User.objects.get(_id=update.message.chat.id), active=True)
    if alerts:
        reply = f'You currently have {alerts.count()} sirens enabled:\n\n'
        for i, alert in enumerate(alerts):
            reply += f'{i+1}. {alert.location.address}\n\n'
        await update.message.reply_text(reply)

    else:
        await update.message.reply_text('You currently have no sirens enabled.')


def process_update(update):
    
    # parses data from Update object of bot.get_updates(). adds to database and dispatches responses

    logger = logging.getLogger("process_update")
    
    logger.info(f"{update.update_id}:{update.effective_user.id}:{update.message.text}")

    # (update) can be Dict, Update object, or list of Update objects
    if type(update) == list:
        for u in update:
            process_update(u)
        return
    
    message = Message(update_id=update.update_id)

    if update.message.text:
        message.text = update.message.text

    if update.effective_chat.type.name == "PRIVATE":
        message.receiver = user_bot
        message.chat_id = update.message.chat_id
        # check sender and add User to database if needed
        try:
            message.sender = User.objects.get(_id=update.message.from_user.id)
        except:
            add_user(update)
            message.sender = User.objects.get(_id=update.message.from_user.id)
        message.timestamp = update.message.date
        message.message_id = update.message.message_id

    else:
        # if it is a chatroom
        try:
            message.receiver = User.objects.get(_id=update.effective_chat.id)
            message.sender = User.objects.get(_id=update.channel_post.sender_chat.id)
        except:
            add_user(update)
            message.receiver = User.objects.get(_id=update.effective_chat.id)
            message.sender = User.objects.get(_id=update.channel_post.sender_chat.id)
        
        message.chat_id = update.channel_post.chat.id
        message.timestamp = update.channel_post.date
        message.message_id = update.channel_post.message_id

    message.save()


def profanity(text):
    
    profanity = ['fuck', 'shit', 'bitch', 'dick', 'cunt', 'ur mom', 'pussy']
    
    for word in profanity:
        if word in text.lower():
            return True
    return False


async def removesiren(update: Update, context: ContextTypes.DEFAULT_TYPE):

    process_update(update)
    
    logger = logging.getLogger("removesiren")

    if update.message.text == '/removesiren':
        await update.message.reply_text('Please enter the address you want to remove')
    else:
        try:
            try:
                address = update.message.text.split('/removesiren ')[1].rstrip(' ')
            except:
                address = update.message.text.split('/removesiren')[1].rstrip(' ')
                    
            user = User.objects.get(_id=update.effective_chat.id)
            alerts = user.alerts.filter(active=True)
            if not alerts:
                await update.message.reply_text('You don\'t currently have any sirens enabled.')
            else:
                for _a in alerts:
                    if _a.location.address == address or _a.location.address.split(' ')[0] == address.split(' ')[0] or str(_a.location.street_number) in address.split(' '):
                        alert = _a
                        break
            
            alert.active = False
            alert.save()
            await update.message.reply_text(f'Removed siren for:\n\
\n\
{alert.location.address}.')
        except:
            logger.error(f"{user._id}:Could not find active Alert \"{address}\"")
            await update.message.reply_text('I\'m not good at this yet, so I could not find that siren.\n\
\n\
Try copying the address exactly.\n\
Use /mysirens to see current sirens.\n\
\n\
You can also try "/removesiren (street number)" of the address')


async def search(update: Update, context: ContextTypes.DEFAULT_TYPE):

    # allows User to search the database for SFD incidents

    logger = logging.getLogger("search")

    process_update(update)
    if update.effective_chat.type.name == "PRIVATE":
        await update.message.reply_text('Still working on that feature...')

async def sirens(update: Update, context: ContextTypes.DEFAULT_TYPE):

    logger = logging.getLogger("sirens")

    # alert section for Siren Bot
    process_update(update)
    if update.effective_chat.type.name == "PRIVATE":
        await update.message.reply_text('Siren Commands:\n\
\n\
/addsiren - Add an alert to be notified of SFD incidents at an address. For example:\n\
\'/addsiren 600 4th Ave\'.\n\
\n\
/removesiren - Remove an alert that you\'ve previously set up.\n\
\n\
/mysirens - See the list of alerts you\'ve set up with Siren Spotter')
            
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):

    # first message someone sends to the bot

    logger = logging.getLogger("start")

    process_update(update)
    if update.effective_chat.type.name == "PRIVATE":
        reply_text = 'Hi! I am the Siren Bot. To see a list of commands, type /help'
        await update.message.reply_text(reply_text)


def strip_command(command, text):

     return text.lower().split(command)[1].lstrip(' ').rstrip(' ')


user_bot = User.objects.get(_id=5251532303)
application = ApplicationBuilder().token(bot_token).build()

start_handler = CommandHandler('start', helpmenu)
addsiren_handler = CommandHandler('addsiren', addsiren)
feedback_handler = CommandHandler('feedback', feedback)
help_handler = CommandHandler('help', helpmenu)
mysirens_handler = CommandHandler('mysirens', mysirens)
removesiren_handler = CommandHandler('removesiren', removesiren)
report_handler = CommandHandler('report', feedback)
search_handler = CommandHandler('search', search)
sirens_handler = CommandHandler('sirens', sirens)

application.add_handler(start_handler)
application.add_handler(addsiren_handler)
application.add_handler(feedback_handler)
application.add_handler(help_handler)
application.add_handler(mysirens_handler)
application.add_handler(removesiren_handler)
application.add_handler(search_handler)
application.add_handler(sirens_handler)

application.run_polling()
