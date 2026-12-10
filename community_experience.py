"""Conversational navigation; explicit permissions stay outside AI inference."""
import os

def enabled():return os.getenv('COMMUNITY_EXPERIENCE_ENABLED','').lower()=='true'
DISPLAY_TO_LEGACY={'1':'1','2':'3','3':'4','4':'5','5':'6','6':'7','7':'8','8':'2'}
MENU='''How can I support you today? 💜

1. 🤝 Find a Support Buddy
2. 📚 Explore resources
3. 💜 Become a Support Buddy
4. 📞 Contact RDSS
5. 👤 My profile and privacy settings
6. 📋 My request / application status
7. 🌐 Change language
8. 💬 Just talk with CareConnect

Choose a number or tell me what you need. You can talk here while waiting for a buddy.
Type 'menu' to return here.'''

def talk(sender,message):
    from chatbot import ask_careconnect
    reply=ask_careconnect(sender,message)
    if not reply:return "I'm having trouble replying just now. You can still type 'resources', 'status' or 'menu'."
    from conversation_context import generated,protect
    generated()
    if not reply.startswith('Sorry, CareConnect AI is temporarily unavailable.'):
        protect(reply)
    return reply

def normalise_choices():
    from handlers import REGISTRATION_FIELDS
    return tuple(field for field in REGISTRATION_FIELDS if field[0]!='rdss') if enabled() else REGISTRATION_FIELDS
