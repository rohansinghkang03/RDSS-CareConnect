"""Immediate supportive response. No automatic incident recording or human-dispatch promise."""
import re
from community_experience import enabled
PATTERN=re.compile(r"\b(?:suicid\w*|kill myself|end my life|want to die|wanna die|hurt myself|self[- ]harm|bunuh diri|nak mati|mahu mati|tak nak hidup|taknak hidup|tidak mahu hidup)\b|不想活|自杀|自殺|想死|结束生命|結束生命|தற்கொலை|சாக வேண்டும்|உயிரை விட",re.I)
def relevant(message):return enabled() and bool(PATTERN.search(message))
def information():
    from conversation_context import protect,current
    if current.get():current.get()['urgent_reply']=True
    protect('995','1771','tel:1771?oai_link_source=model_response_hotline')
    return ("Urgent support in Singapore 💜\n\nFor an immediate medical emergency, call 995 or go to the nearest emergency department. "
            "For human mental health support, call national mindline 1771: [1771](tel:1771?oai_link_source=model_response_hotline).\n\n"
            "CareConnect is a virtual support companion, not an emergency service. Type 'back' for resource categories or 'menu' for the main menu.")
def reply():
    from conversation_context import protect,current
    if current.get():current.get()['urgent_reply']=True
    protect('995','1771','tel:1771?oai_link_source=model_response_hotline')
    return ("I'm glad you told me. Your safety matters. 💜\n\n"
            "If you have already harmed yourself or are in immediate danger, call 995 for an emergency ambulance or go to the nearest emergency department now. "
            "If you can, move away from anything you could use to hurt yourself and ask someone you trust to stay with you.\n\n"
            "For human support in Singapore, call national mindline 1771: [1771](tel:1771?oai_link_source=model_response_hotline).\n"
            "CareConnect is a virtual support companion, not an emergency service.\n\nAre you safe right now?\nType 'resources' for support options or 'menu' for the main menu.")
