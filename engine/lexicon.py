"""Keyword lexicons (English + Hinglish + Hindi) used by the offline parser and the rule judge.

These are deliberately simple. They only drive the OFFLINE fallback and the 'rules'
judge in the ensemble; the main reading is done by the LLM.
"""
import re

def rx(words):
    return re.compile(r"(" + "|".join(words) + r")", re.I)

REVEAL = rx([
    r"secret", r"truth", r"photo", r"letter", r"\b(the|his|her|last|their) will\b", r"\bdna\b", r"report", r"envelope", r"\bring\b",
    r"\bfile\b", r"recording", r"video", r"pregnan", r"married", r"\bheir", r"real name", r"contract",
    r"proof", r"document", r"certificate", r"\bbirth(?!day)", r"adopt", r"twin", r"alive", r"locket", r"diary",
    r"\bceo\b", r"\bowner\b", r"\bowns\b", r"signature", r"never told you", r"all this time", r"turned out", r"first wife", r"declared dead", r"kept a copy", r"real identity", r"malkin", r"नाम पर", r"chairman", r"owner of", r"real father", r"real mother", r"black card", r"undercover", r"disguis", r"malik", r"sach", r"raaz", r"saboot", r"asli", r"lifafa", r"kaagaz", r"khat", r"tasveer", r"handwriting", r"property", r"मालिक", r"चेयरमैन", r"खरीद", r"वसीयत", r"सच", r"राज़", r"राज", r"सबूत", r"तस्वीर", r"खत",
])
CONFLICT = rx([
    r"slap", r"throws?", r"shove", r"push", r"grab", r"scream", r"shout", r"how dare", r"get out", r"liar",
    r"cheat", r"threat", r"humiliat", r"insult", r"laughs? at", r"mock", r"fire you", r"you'?re fired",
    r"kick", r"tears? (up|apart)", r"\brips?\b", r"spill", r"\b(on|onto) the (\w+ )?floor\b", r"\bknocks?\b", r"splatter", r"smirk", r"\bdumps?\b", r"\btips?\b.{0,30}\b(onto|over|on)\b", r"pours? .{0,20} (on|over)", r"accus", r"steal", r"police", r"\bno!", r"\bhits?\b", r"betray",
    r"divorce", r"blackmail", r"\bkneel", r"\bbegs?\b", r"\bbegg(ed|ing)\b", r"thappad", r"or else", r"(you|he|she)('ll| will) (pay|regret)", r"watch what happens", r"payback", r"revenge", r"\bdestroy", r"\bruin", r"\bregret", r"ends tonight", r"lock the door", r"\bbluff", r"badla", r"barbaad", r"bahar nikal", r"gareeb", r"बदला", r"बर्बाद", r"खाली कर", r"मिट्टी में", r"வேலைக்காரன்", r"அனாதை", r"nikal", r"chup", r"dhokha", r"beizzati",
    r"badtameez", r"phenk", r"chheen", r"zameen par", r"hanste", r"maar", r"jhoot", r"jhooth", r"थप्पड़", r"औकात", r"फेंक", r"चिल्ला", r"धमकी", r"झूठ", r"ज़लील", r"जलील", r"बेइज्जती", r"निकल", r"चुप", r"धोखा", r"बेइज़्ज़ती", r"तलाक",
])
EMOTION = rx([
    r"tears?\b", r"\bcr(y|ies|ied|ying)\b", r"\bsob(s|bed|bing)?\b", r"shak(es|ing)", r"trembl", r"\brage\b", r"furious", r"shock",
    r"gasp", r"froze|frozen|freezes", r"devastat", r"humiliat", r"triumph", r"smirk", r"broken", r"heartbreak",
    r"terrified", r"panic", r"stunned", r"aansu", r"ro (rahi|raha)", r"आँसू", r"रो",
])
REACTION = rx([r"reaction", r"close[- ]up", r"\bcu\b", r"stares?", r"freezes|frozen", r"gasps?", r"eyes widen",
               r"turns? pale", r"jaw drops", r"looks? up", r"stunned"])
GREETING = rx([r"\bhello\b", r"\bhi\b", r"good morning", r"namaste", r"how are you", r"welcome",
               r"establishing", r"title card", r"logo", r"sunrise", r"wide shot of (the )?city", r"kaise ho"])
QUESTION_WORD = rx([r"\bwho\b", r"\bwhy\b", r"\bwhat\b", r"\bhow\b", r"\bwhere\b", r"kaun", r"kyun", r"\bkya\b",
                    r"kaise", r"kahan", r"क्यों", r"कौन", r"क्या", r"कैसे", r"कहाँ"])
CLOSE = rx([r"because", r"the truth is", r"i'?m your", r"it was me", r"that'?s why", r"now you know",
            r"kyunki", r"sach yeh hai", r"इसलिए", r"क्योंकि"])
EXPOSITION = rx([r"when i was", r"years ago", r"you know how", r"as you know", r"my family", r"back then",
                 r"growing up", r"let me explain", r"the thing is", r"long story", r"remember when",
                 r"bachpan", r"saal pehle", r"you said", r"you told me", r"i keep thinking", r"years ago"])
ENTRY = rx([r"walks in", r"enters", r"door opens", r"bursts in", r"arrives", r"appears", r"steps in"])
CUT = rx([r"cut to black", r"smash cut", r"freeze frame", r"—\s*$", r"\.\.\.\s*$", r"to be continued"])
SHOUT = rx([r"shout", r"scream", r"yell", r"!{2,}", r"\(angry\)", r"\(furious\)"])

STRONG_EMOTIONS = {"shame", "rage", "anger", "triumph", "shock", "fear", "grief", "humiliation", "betrayal", "despair", "terror"}
