"""Immediate supportive response. No automatic incident recording or human-dispatch promise."""
import re
from community_experience import enabled
PATTERN=re.compile(r"\b(?:suicid\w*|kill myself|end my life|want to die|wanna die|hurt myself|self[- ]harm|bunuh diri|nak mati|mahu mati|tak nak hidup|taknak hidup|tidak mahu hidup)\b|不想活|自杀|自殺|想死|结束生命|結束生命|தற்கொலை|சாக வேண்டும்|உயிரை விட",re.I)
def relevant(message):return enabled() and bool(PATTERN.search(message))
def _contacts():
    # Contacts supplied by RDSS in the beta PDF/HTML; mindline phone also checked
    # with the connected helpline lookup on 24 December 2026. Plain text works in WhatsApp.
    from conversation_context import protect,current
    if current.get():current.get()['urgent_reply']=True
    protect('999','995','1771','6669 1771','1767','9151 1767')
    return ("Mental health support: call national mindline 1771 or WhatsApp 6669 1771.\n"
            "For suicidal thoughts: call Samaritans of Singapore (SOS) at 1767 or WhatsApp 9151 1767.")

def information():
    return ("Urgent support in Singapore 💜\n\n"
            "For immediate danger, call 999 for police or 995 for an emergency ambulance. "
            "You can also go to the nearest hospital emergency department.\n\n"+_contacts()+"\n\n"
            "CareConnect is a virtual support companion, not an emergency service. Type 'back' for resource categories or 'menu' for the main menu.")
def reply():
    return ("I'm glad you told me. Your safety matters. 💜\n\n"
            "If you have already harmed yourself or are in immediate danger, call 995 for an emergency ambulance, "
            "999 if you need police, or go to the nearest emergency department now. "
            "If you can, move away from anything you could use to hurt yourself and ask someone you trust to stay with you.\n\n"
            +_contacts()+"\n\nCareConnect is a virtual support companion, not an emergency service. "
            "It does not automatically contact RDSS or emergency services.\n\nAre you safe right now?\n"
            "Type 'resources' for support options or 'menu' for the main menu.")
